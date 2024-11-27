from fastapi import FastAPI, APIRouter, Query, File, UploadFile, Request
import uvicorn
from starlette.exceptions import HTTPException as StarletteHTTPException
from typing import Union, List, Optional
import easyocr
import torch
from transformers import WhisperForConditionalGeneration
from transformers import WhisperFeatureExtractor
from transformers import WhisperTokenizer
from transformers import pipeline
from contextlib import asynccontextmanager
from copy import deepcopy
import soundfile as sf
from io import BytesIO
import numpy as np
import datetime as dt
import yaml
import os

import logging
logger = logging.getLogger(__name__)

from streamlit_octostar_utils.api_crafter.nifi import NifiEntityModel, NifiContextManager, NifiFragmenter
from streamlit_octostar_utils.api_crafter.fastapi import Route, CommonModels, DefaultErrorRoute, RequestCancelledMiddleware, RoutesQueue, RouteContextManager, DEFAULT_PROCESSOR_SUFFIX
from streamlit_octostar_utils.nlp.ner import detect_language as detect_language_fn


PROCESSOR_NAME = "audio_transcription"
TRANSCRIPTION_BATCH_SIZE = 8
CHUNK_LENGTH_S = 30

def get_inner_model():
    wisper_type = "openai/whisper-medium"
    feature_extractor = WhisperFeatureExtractor.from_pretrained(wisper_type)
    tokenizer = WhisperTokenizer.from_pretrained(wisper_type)
    model = WhisperForConditionalGeneration.from_pretrained(wisper_type)
    return model, tokenizer, feature_extractor

routes_queue = RoutesQueue() #provare ad eliminare
inner_model = get_inner_model()

def get_model(model, tokenizer, feature_extractor, language=None):
    def _run_get_model(audio_input, batch_size):
        task = "translate" if language == "en" else "transcribe"
        generate_kwargs = dict()
        generate_kwargs['task'] = task
        if language and task == "transcribe":
            generate_kwargs['language'] = language
        model_pipe = pipeline(
            "automatic-speech-recognition",
            model=model,
            feature_extractor=feature_extractor,
            tokenizer=tokenizer,
            chunk_length_s=CHUNK_LENGTH_S,
            stride_length_s=(4, 2),
            device="cuda:0" if torch.cuda.is_available() else "cpu",
        )
        return model_pipe(
            audio_input,
            batch_size=batch_size,
            return_timestamps=True,
            generate_kwargs=generate_kwargs
        )
    return lambda audio_input, batch_size: _run_get_model(audio_input, batch_size)

@asynccontextmanager
async def lifespan(app: FastAPI):
    routes_queue.start_worker()
    yield
    await routes_queue.shutdown()

app = FastAPI(title="Audio Transcriptor API", version="0.5.0",
              description='Audio Transcriptor is capable of extracting text from an audio file, with the option to also select the language.',
              lifespan=lifespan)
app.add_middleware(RequestCancelledMiddleware)
DefaultErrorRoute.add_default_exceptions_handler(app)
router = APIRouter(prefix="/api")

def interpolate_nan(array):
    array = array.copy()
    nans = np.isnan(array)
    def get_x(a):
        return a.nonzero()[0]
    array[nans] = np.interp(get_x(nans), get_x(~nans), array[~nans])
    return array

def format_timedelta(td):
    minutes, seconds = divmod(td.seconds, 60)
    hours, minutes = divmod(minutes, 60)
    millis = int(round(td.microseconds/1000, 0))
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}.{millis:03d}"

def formatted_timestamps(file, predictions):
  formatted_predictions = predictions.copy()
  if len(formatted_predictions) > 0:
    first_timestamp = 0 if not formatted_predictions[0]['timestamp'][0] else formatted_predictions[0]['timestamp'][0]
    last_timestamp = sf.info(BytesIO(file)).duration if not formatted_predictions[-1]['timestamp'][1] else formatted_predictions[-1]['timestamp'][1]
    timestamps_serie_back = np.array([formatted_predictions[j]['timestamp'][0] for j in range(1, len(formatted_predictions))], dtype='float')
    timestamps_serie_forw = np.array([formatted_predictions[j]['timestamp'][1] for j in range(len(formatted_predictions)-1)], dtype='float')
    timestamps_serie_back[np.isnan(timestamps_serie_back)] = timestamps_serie_forw[np.isnan(timestamps_serie_back)]
    timestamps_serie = [first_timestamp] + timestamps_serie_back.tolist() + [last_timestamp]
    timestamps_serie = interpolate_nan(np.array(timestamps_serie, dtype='float'))
    for j in range(len(formatted_predictions)):
        formatted_predictions[j]['formatted_timestamp'] = (
            format_timedelta(dt.timedelta(seconds=timestamps_serie[j])),
            format_timedelta(dt.timedelta(seconds=timestamps_serie[j+1]))
        )
    
    return formatted_predictions

def transcribe_all_files(files, translation_language=None):
    model, tokenizer, feature_extractor = get_inner_model()
    transcribe_model = get_model(model, tokenizer, feature_extractor)
    if translation_language is not None:
        translate_model = get_model(model, tokenizer, feature_extractor, translation_language)
    transcriptions = []
    for i, file in enumerate(files):
        transcription = {}
        predictions = transcribe_model(deepcopy(file), batch_size=TRANSCRIPTION_BATCH_SIZE)['chunks']
        for j in range(len(predictions)):
            predictions[j]['text'] = predictions[j]['text'].strip()
        predictions = formatted_timestamps(file, predictions)
        transcription['transcription'] = predictions
        transcription['selected_indices'] = list(range(len(predictions)))
        transcription['detected_language'] = detect_language_fn("\n".join([pred['text'] for pred in predictions]))

        if translation_language:
            predictions_translation = translate_model(deepcopy(file), batch_size=TRANSCRIPTION_BATCH_SIZE)['chunks']
            for j in range(len(predictions_translation)):
                predictions_translation[j]['text'] = predictions_translation[j]['text'].strip()
            predictions_translation = formatted_timestamps(file, predictions_translation)
            transcription['translation'] = predictions_translation
            transcription['selected_indices'] = list(range(len(predictions_translation)))
        else:
            transcription['translation'] = None
        transcriptions.append(transcription)
    return transcriptions

class PingRoute(Route):
    @router.get("/ping", summary='Ping to check whether the back-end is alive.', status_code=200,
                responses=DefaultErrorRoute.error_responses)
    def get() -> CommonModels.OKResponseModel:
        return CommonModels.OKResponseModel()

class TranscribeAudioRoute(Route):
    success_responses = {
        200: {
            "description": "Successful Response",
            "content": {
                "application/json": {
                    "example": {"data": ["Hello world! This is extracted from a file.", None], "status": "success"}
                }
            }
        }
    }
    
    priority = 10
    route_name = "transcribe_audio"
    
    class ResponseModel(CommonModels.DataResponseModel):
        data: Union[List[Optional[str]], List[Optional[List[str]]]]
        status: str = "success"
    
    @router.post("/transcribe-audio", summary="Transcribe audio from a list of audio-like files.", status_code=200,
                 responses = {**success_responses, **DefaultErrorRoute.error_responses})
    async def post(files: List[UploadFile] = File(), 
                   translation_language: str | None = None) -> ResponseModel:
        """
        This API attempts to transcribe audio from any audio-like file, regardless of its format.
        """
        files = [await file.read() for file in files]
        def _task():
            texts = []
            try:
                list_results = TranscribeAudioRoute.extract_text_from_audio(files, translation_language)
                texts.append(f"{list_results}")
            except Exception as e:
                texts.append(f"{type(e).__name__}: {str(e)}")
            return texts
        async with RouteContextManager("processor." + PROCESSOR_NAME + TranscribeAudioRoute.route_name + "." + DEFAULT_PROCESSOR_SUFFIX,
                                       TranscribeAudioRoute.priority, routes_queue) as async_ctx:
            texts = await async_ctx.run_task(lambda: _task())
        return TranscribeAudioRoute.ResponseModel(data=texts)

    def extract_text_from_audio(files, translation_language):
        list_results = transcribe_all_files(files, translation_language)
        return list_results
        
    async def from_nifi(nifi_context, nifi_batches, processor_name):
        def _task():
            for batch in nifi_batches:
                config = batch.config
                do_translate = config.get('do_translate', "true").upper() == "TRUE"
                translation_language = config.get('translation_language', 'english') if do_translate else None
                for entity in batch.entities:
                    try:
                        list_output = TranscribeAudioRoute.extract_text_from_audio([entity.contents], translation_language)
                        mode = 'translation' if do_translate else 'transcription'
                        text = "\n".join(item['text'] for item in list_output[0][mode])
                        detected_language = translation_language if do_translate else list_output[0]['detected_language']
                    except BaseException as e:
                        nifi_context.raise_exception(entity, e)
                        text = None
                    if text:
                        entity.add_metadata({'extract:txt': text,
                                             'extract:src': 'audio-transcript',
                                             'extract:txtLang': detected_language})
                        entity.update_last_timestamp()
                        if entity.is_fragmented():
                            defragment_strategy = {
                                'fields': {
                                    'extract:txt': {
                                        'op': 'STRCONCAT'
                                    }
                                }
                            }
                            NifiFragmenter.push_defragment_strategy(entity, defragment_strategy)
            return nifi_batches
        async with RouteContextManager(processor_name, TranscribeAudioRoute.priority, routes_queue) as async_ctx:
            nifi_batches = await async_ctx.run_task(lambda: _task())
        return nifi_batches

class NifiRoute(Route):
    success_responses = {
        200: {
            "description": "Successful Response",
            "content": {
                "application/json": {
                }
            }
        }
    }
    
    @router.post("/nifi/{op:path}", summary='Entrypoint for any Nifi request.', status_code=200,
                 responses={**success_responses, **DefaultErrorRoute.error_responses})
    async def post(op: str,
                   request: Request) -> List[NifiEntityModel]:
        """
        Any request coming from Nifi should enter from here.
        Note that:
        - The **op** parameter should be any of the other endpoints, including path parameters
        - The query parameters should match those of that endpoint, plus any defined here
        - The body parameters should be a list of entities in Nifi format, which also replace form parameters
        """
        path_params = []
        op = op.split("/")
        if len(op) > 1:
            path_params = op[1:]
        op = op[0]
        query_params = request.query_params
        processor_suffix = query_params['processor_suffix']
        body = await request.json()
        with NifiContextManager(body) as nifi_context:
            processor_name = "processor." + PROCESSOR_NAME + "." + op.replace("-", "_") + "." + processor_suffix
            entity_batches = nifi_context.receive_input(body, processor_name)
            match op:
                case "transcribe-audio":
                    entity_batches = await TranscribeAudioRoute.from_nifi(nifi_context, entity_batches, processor_name)
                case _:
                    raise StarletteHTTPException(401, f"Route {op} is forbidden for NiFi.")
            entities = nifi_context.send_output(entity_batches, processor_name)
            return [NifiEntityModel(**entity) for entity in nifi_context.jsonify(entities)['content']]

app.include_router(router)

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8502)