import json
import filetype
import streamlit as st
from typing import TypedDict
import traceback
import mimetypes
import pandas as pd
from nltk import PunktSentenceTokenizer
import datetime as dt
import dateutil.parser as dt_parser
mimetypes.init()
mimetypes.add_type("text/csv", ".csv") # Fix weird bug with .csv not being recognized

from streamlit_octostar_research.desktop import get_context
from octostar.utils.workspace import get_files_tree, read_file
from octostar.utils.ontology import query_ontology
from streamlit_octostar_utils.ontology.inheritance import is_child_concept

from .chunk_helper import ChunksGroup, ChunkData, NotChunkedChunkData, json_as_text
from .params import MAX_CHUNK_LENGTH


class ContinueException(Exception):
    def __init__(self, context_validity, message=None):
        self.message = message
        self.context_validity = context_validity
        super().__init__(self.message)

class EntityData(TypedDict):
    name: str
    uid: str
    workspace: str
    entity_type: str
    filetype: str
    original_record: dict
    contents: bytes
    chunks: ChunksGroup
    os_last_updated_at: dt.datetime
    os_created_at: dt.datetime
    os_created_by: str

    
def build_record_chunks(entity, client):
    def _build(type, chunks_group):
        record_fields = {k: v for k, v in entity.get('original_record', {}).items() if not k.startswith('os_') and k not in ['entity_label', 'entity_type', 'entity_id'] and v is not None}
        record_str = ChunkData.pack_in_chunks(json_as_text(record_fields).split("\n"))
        return [ChunkData(type, chunks_group, elem, {}) for elem in record_str]
    return lambda t, cg: _build(t, cg)
        
def build_text_chunks(entity, client):
    def _split_sentences(text, max_length):
        tokenizer = PunktSentenceTokenizer()
        initial_sentences = tokenizer.tokenize(text)
        refined_sentences = []
        for sentence in initial_sentences:
            if len(sentence) > max_length:
                parts = sentence.split()
                current_part = []
                current_length = 0
                for word in parts:
                    if current_length + len(word) + 1 > max_length:
                        refined_sentences.append(' '.join(current_part))
                        current_part = [word]
                        current_length = len(word)
                    else:
                        current_part.append(word)
                        current_length += len(word) + 1
                if current_part:
                    refined_sentences.append(' '.join(current_part))
            else:
                refined_sentences.append(sentence)
        return refined_sentences
    def _build(type, chunks_group):
        text_str = []
        if (entity.get('filetype') or "").startswith('text'):
            if not entity['contents']:
                entity['contents'] = client.execute(read_file.sync, entity['workspace'], entity['uid'], decode=False)
            try:
                text_str = entity['contents'].decode('utf-8')
            except UnicodeDecodeError:
                text_str = []
        elif ((entity.get('original_record') or {}).get('os_item_content') or {}).get('extract:txt'):
            text_str = entity['original_record']['os_item_content']['extract:txt']
        if text_str:
            text_str = "TEXT CONTENTS: " + text_str
            text_str = _split_sentences(text_str, MAX_CHUNK_LENGTH)
            text_str = ChunkData.pack_in_chunks(text_str)
        return [ChunkData(type, chunks_group, elem, {}) for elem in text_str]
    return lambda t, cg: _build(t, cg)
    
def build_contents_chunks(entity, client):
    def _build(type, chunks_group):
        handler = lambda x: x  ## TODO: Define an handler depending on the type of data, e.g. images
        if not entity['contents']:
            entity['contents'] = client.execute(read_file.sync, entity['workspace'], entity['uid'], decode=False)
        return [NotChunkedChunkData(type, chunks_group, entity['contents'], handler, {})] 
    return lambda t, cg: _build(t, cg)

def build_metadata_chunks(entity, client):
    def _build(type, chunks_group):
        meta_str = []
        if (entity.get('original_record') or {}).get('os_item_content'):
            metadata = entity['original_record']['os_item_content']
            if metadata.get('extract:txtLang'):
                meta_str.append("Language " + entity['original_record']['os_item_content']['extract:txtLang'] + "|")
            if metadata.get('ner:entities'):
                entities = ",".join([" ".join([e[0], e[1]]) for e in entity['original_record']['os_item_content']['ner:entities']])
                meta_str.append("Entities [" + entities + "]" + "|")
            if metadata.get('image:annotations'):
                tags = ",".join(set([e['label'] for e in entity['original_record']['os_item_content']['image:annotations'] if e['source'] != "ocr"]))
                meta_str.append("Image contains [" + tags + "]" + "|")
            for field_name, field_value in sorted((metadata.get('extract:metadata') or {}).items(), key=lambda x: len(str(x[1]))):
                meta_str.append(json_as_text({field_name:field_value}) + "|")
        ## add here creation date, creation author, modification date/author
        meta_str = ChunkData.pack_in_chunks(meta_str)
        return [ChunkData(type, chunks_group, elem, {}) for elem in meta_str]
    return lambda t, cg: _build(t, cg)

def build_base_chunks(entity, client):
    def _build(type, chunks_group):
        base_str = ""
        base_str += " ".join([w.capitalize() for w in str(entity['entity_type']).split()]) + " " + str(entity['name']) + "|"
        if is_child_concept(entity['entity_type'], 'os_file', st.session_state['input']['ontology']):
            base_str += str(entity['filetype']) + "|"
        if entity['uid']:
            base_str += "UUID " + str(entity['uid'])
        if len(base_str) > MAX_CHUNK_LENGTH:
            base_str = base_str[:MAX_CHUNK_LENGTH]
        return [ChunkData(type, chunks_group, base_str, {})]
    return lambda t, cg: _build(t, cg)
    
def parse_context_metadata(data):
    if not data:
        return dict()
    elif isinstance(data, dict):
        return data
    else:
        try:
            data = data.replace("`", "\"")
            return json.loads(data)
        except json.JSONDecodeError:
            return dict()
        
def recognize_filetype(file, filename):
    from_name_guess, _ = mimetypes.guess_type(filename)
    from_file_guess = filetype.guess(file)
    if from_file_guess:
        from_file_guess = from_file_guess.mime
    recognized_filetype = None
    if not from_file_guess and not from_name_guess:
        recognized_filetype = "unknown"
    elif not (from_file_guess and from_name_guess):
        recognized_filetype = from_file_guess or from_name_guess
    elif from_file_guess.split("/", 1)[0] != from_name_guess.split("/", 1)[0]:
        recognized_filetype = from_file_guess
    elif from_file_guess.split("/", 1)[-1] != from_name_guess.split("/", 1)[-1]:
        recognized_filetype = from_name_guess
    else:
        recognized_filetype = from_name_guess
    return recognized_filetype
            
def get_context_entities(client):
    context = get_context()
    try:
        if not context:
            raise ContinueException(context_validity="empty")
        else:
            st.session_state['input']['entities'] = list()
            if context['record']['entity_type'] == 'os_folder':
                records = client.execute(get_files_tree.sync,
                                         context['record']['os_workspace'],
                                         context['record']['os_entity_uid'],
                                         True, True, True, False)
            elif context['record']['entity_type'] == 'os_workspace':
                records = client.execute(query_ontology.sync, f"SELECT * FROM etimbr.os_workspace_item WHERE os_workspace='{context['record']['os_entity_uid']}'")
            else:
                records = [context['record']]
            for record in records:
                entity = EntityData()
                entity['is_invalid'] = False
                entity['original_record'] = record
                for field, parser in [('os_last_updated_at', dt_parser.parse), ('os_created_at', dt_parser.parse), ('os_created_by', lambda x: x)]:
                    if field in entity['original_record'] and bool(entity['original_record'][field]):
                        entity[field] = parser(entity['original_record'][field])
                    else:
                        entity[field] = None
                if 'os_item_content' in entity['original_record']:
                    entity['original_record']['os_item_content'] = parse_context_metadata(entity['original_record']['os_item_content'])
                entity['entity_type'] = record['entity_type']
                entity['name'] = record.get('entity_label') or "Unknown entity"
                entity['uid'] = record['os_entity_uid']
                entity['workspace'] = record['os_workspace']
                if is_child_concept(entity['entity_type'], 'os_file', st.session_state['input']['ontology']):
                    entity['contents'] = None
                    entity['filetype'] = record.get('os_item_content_type')
                entity['chunks'] = ChunksGroup(entity, {
                    'base': build_base_chunks(entity, client),
                    'record': build_record_chunks(entity, client),
                    'metadata': build_metadata_chunks(entity, client),
                    'text': build_text_chunks(entity, client)
                })
                st.session_state['input']['entities'].append(entity)
    except Exception as e:
        if not isinstance(e, ContinueException):
            print(f"Exception occurred: {e}")
            print(f"Traceback: {traceback.format_exc()}")
            raise e
        file_upload = st.file_uploader("Choose files", accept_multiple_files=True)
        if file_upload:
            st.session_state['input']['entities'] = list()
            if not isinstance(file_upload, list):
                file_upload = [file_upload]
            for file in file_upload:
                new_file = EntityData()
                new_file['is_invalid'] = False
                new_file['workspace'] = None
                new_file['original_record'] = dict()
                new_file['uid'] = None
                new_file['entity_type'] = 'os_file'
                for field in ['os_last_updated_at', 'os_created_at', 'os_created_by']:
                    new_file[field] = None
                new_file['contents'] = file.getvalue()
                new_file['name'] = file.name or "Unknown entity"
                new_file['filetype'] = recognize_filetype(new_file['contents'], new_file['name'])
                new_file['chunks'] = ChunksGroup(new_file, {
                    'base': build_base_chunks(new_file, client),
                    'record': build_record_chunks(new_file, client),
                    'metadata': build_metadata_chunks(new_file, client),
                    'text': build_text_chunks(new_file, client)
                })
                st.session_state['input']['entities'].append(new_file)
    if st.session_state['input']['entities'] is not None:
        st.session_state['state']['entities_df'] = build_initial_df(st.session_state['input']['entities'])
        st.rerun()
            
def build_initial_df(entities):
    df = pd.DataFrame(data={
        'is_selected': [True]*len(entities),
        'entity_uid': [entity['uid'] for entity in entities],
        'entity_label': [entity['name'] for entity in entities],
        'entity_type': [[entity['entity_type']] for entity in entities],
        'full_record': [json_as_text({k:v for k, v in entity['original_record'].items() if v is not None}) for entity in entities],
        'last_updated_at': [entity['os_last_updated_at'] for entity in entities],
        'created_by': [entity['os_created_by'] for entity in entities]
    })
    st.session_state['state']['standard_columns'] = list(df.columns)
    return df