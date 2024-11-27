import streamlit as st
from streamlit.errors import StreamlitAPIException
import os
from openai import AsyncOpenAI
import math
import json
import nltk
from sentence_transformers import SentenceTransformer
from streamlit_lottie import st_lottie
import uuid
import logging
logger = logging.getLogger(__name__)

from streamlit_octostar_research.os_contextmenu import os_contextmenu
from streamlit_octostar_research.os_dropzone import os_dropzone
from streamlit_octostar_research.desktop import open as os_open, result as os_result
from octostar.utils.ontology import fetch_ontology_data
from octostar.utils.workspace import read_file
from octostar.client import dev_mode
from streamlit_octostar_utils.threading.async_task_manager import AsyncTaskManager
from streamlit_octostar_utils.threading.session_callback_manager import SessionCallbackManager
from streamlit_octostar_utils.style.common import hide_streamlit_header
from streamlit_octostar_utils.octostar.permissions import get_workspaces
from streamlit_octostar_utils.octostar.client import impersonating_running_user
from streamlit_octostar_utils.ontology.inheritance import is_child_concept

from utils.params import OPENAI_TOKEN, OPENAI_MODEL, MAX_TOKENS_PER_PROMPT, MessageType
from utils.entity_helper import get_context_entities, json_as_text
from utils.search_helper import filter_by_concept_type_widget, filter_by_datetime_widget, filter_by_string_lowcardinality_widget, filter_by_string_regex_widget, filter_by_answer_widget
from utils.task_helper import recognize_task
from utils.prompt_helper import build_prompts, prepend_base_instructions, prepend_general_context
from utils.model_helper import send_multiple_requests_as_thread

DEV_MODE = False
WIDGETS_PER_PAGE = 3
BASE_INSTRUCTIONS = "You are a Detective Police assistant. Answer concisely and straight to the point. Never say 'As an AI model'. Please only answer according to the given contexts, do not provide an hypothetical/example answer unless explicitly asked."
CIRCLE_COLORS = ["🔴", "🟢", "🔵", "🟡", "🟠", "🟣", "🟤", "⚪", "⚫"]

st.set_page_config(layout='wide')

def handle_chat(user_input_key, entities_df):
    user_input = st.session_state[user_input_key]
    if st.session_state['state']['chat_history']:
        st.session_state['state']['prev_chat_histories'].append(st.session_state['state']['chat_history'])
    st.session_state['state']['chat_history'] = []
    st.session_state['state']['openai_request_show_progress_ui'] = False
    messages = []
    messages = prepend_base_instructions(BASE_INSTRUCTIONS, messages)
    messages = prepend_general_context(messages, st.session_state['state']['context'])
    task = recognize_task(user_input, st.session_state['state']['embed_model'])
    with st.spinner("Reading data..."):
        workflow, history = build_prompts(
            st.session_state['state']['client'],
            messages,
            [(i, st.session_state['input']['entities'][i]) for i in entities_df.index],
            entities_df,
            task,
            user_input,
            int(min(st.session_state['config'][OPENAI_MODEL]["context"], float('inf') if not MAX_TOKENS_PER_PROMPT else MAX_TOKENS_PER_PROMPT)),
            1
        )
    st.session_state['state']['chat_history'] = history
    st.session_state['state']['openai_request_other_data'] = {
        'entities_df': entities_df,
        'task': task
    }
    send_multiple_requests_as_thread(st.session_state['state']['client'], workflow)
    st.session_state['state']['openai_request_show_progress_ui'] = True

@st.experimental_fragment(run_every=1)
def multiple_requests_progress_update():
    if st.session_state['state']['openai_request_show_progress_ui']:
        st.session_state['state']['openai_request_task_data'] = st.session_state['openai_request_manager'].get_result(st.session_state['state']['openai_request_task_data']['id'])
        if st.session_state['state']['openai_request_task_data']['data'] is not None:
            st.session_state['state']['openai_request_task_data']['data'].apply_task_output_incremental(st)
        if st.session_state['state']['openai_request_task_data']['status'].value >= 10:
            st.session_state['state']['openai_request_show_progress_ui'] = False
            workflow = st.session_state['state']['openai_request_task_data']['data']
            task = st.session_state['state']['openai_request_other_data']['task']
            entities_df = st.session_state['state']['openai_request_other_data']['entities_df']
            handle_chat_response(workflow, task, entities_df)
            st.rerun()
        if st.session_state['state']['openai_request_task_data'] and st.session_state['state']['openai_request_task_data']['data']:
            computed_values = []
            for e in st.session_state['state']['openai_request_task_data']['data'].steps:
                try:
                    if e.parsed and (e.parsed['role'] != 'error' or e.given_up):
                        computed_values.append(e)
                except:
                    pass                    
            computed_values = len(computed_values)
            percent = computed_values / len(st.session_state['state']['openai_request_task_data']['data'].steps)
        else:
            percent = 0
        st.progress(percent, str(int(percent*100)) + "%")
        is_running = bool(st.session_state['state']['openai_request_task_data']) and st.session_state['state']['openai_request_task_data']['status'].value < 10
        if st.button("Stop", disabled=not is_running):
            st.session_state['openai_request_manager'].cancel(st.session_state['state']['openai_request_task_data']['id'])
            st.session_state['openai_request_manager'].join(st.session_state['state']['openai_request_task_data']['id'])
            st.session_state['state']['openai_request_task_data'] = st.session_state['openai_request_manager'].get_result(st.session_state['state']['openai_request_task_data']['id'])
            st.session_state['state']['openai_request_show_progress_ui'] = False
            st.session_state['state']['chat_history'].append({'role': 'error', 'content': "User has interrupted the query.", '#type': MessageType.ERROR.value})
            st.rerun()

def handle_chat_response(workflow, task, entities_df):
    st.session_state['state']['curr_widgets_page'] = 1
    if workflow.output['role'] == 'error':
        st.session_state['state']['chat_history'].append(workflow.output)
        return
    explanation_text, proposals_text, proposals = workflow.build_context_explanation(st.session_state)
    final_response = st.session_state['state']['last_question_final_response']
    relevant_entities = st.session_state['state']['last_question_relevant_entities']
    if final_response:
        st.session_state['state']['chat_history'].append({'role': 'assistant',
                                                        'content': final_response,
                                                        '#type': MessageType.CHATBOT_RESPONSE.value})
    _ = '''
    if explanation_text:
        st.session_state['state']['chat_history'].append({'role': 'assistant',
                                                          'content': explanation_text,
                                                          "#entities": relevant_entities,
                                                          '#type': MessageType.CHATBOT_EXPLANATION.value})
    if proposals:
        st.session_state['state']['chat_history'].append({'role': 'assistant',
                                                        'content': proposals_text,
                                                        "#proposals": proposals,
                                                        '#type': MessageType.CHATBOT_PROPOSALS.value})
    '''

def show_sources_widget(entities, client):
    widgets_per_row = 3
    with st.expander(f"Source entities ({len(entities)})"):
        col1, _, col3 = st.columns([0.4, 0.2, 0.4])
        with col3:
            if math.ceil(len(entities))/WIDGETS_PER_PAGE > 1:
                st.session_state['state']['curr_widgets_page'] = st.number_input("Current entities page", min_value=1, label_visibility="collapsed", 
                                                                max_value=math.ceil(len(entities)/WIDGETS_PER_PAGE),
                                                                value=1)
            else:
                st.session_state['state']['curr_widgets_page'] = 1
        with col1:
            st.markdown("**Page " + str(st.session_state['state']['curr_widgets_page']) + "** out of **" + str(math.ceil(len(entities)/WIDGETS_PER_PAGE)) + "**.")
        cols = st.columns(widgets_per_row)
        for i in range((st.session_state['state']['curr_widgets_page']-1)*WIDGETS_PER_PAGE,
                    min(len(entities), (st.session_state['state']['curr_widgets_page']-1)*WIDGETS_PER_PAGE+WIDGETS_PER_PAGE)):
            entity = entities[i]
            with cols[i%widgets_per_row]:
                scol1, scol2 = st.columns([0.9, 0.1])
                with scol1:
                    st.write("##### " + entity['name'])
                with scol2:
                    if entity.get('original_record'):
                        os_contextmenu(item=entity['original_record'], label='⋮')
                with st.container(height=250):
                    try:
                        if not is_child_concept(entity['entity_type'], 'os_file', st.session_state['input']['ontology']):
                            record = entity.get('original_record')
                            if record:
                                record = [(k, v) for k, v in record.items() if not k.startswith('os_') and v is not None]
                                for j in range(math.ceil(len(record)/3)):
                                    scols = st.columns(3)
                                    for k in range(3):
                                        if j*3+k < len(record):
                                            with scols[k]:
                                                st.markdown(f"**{record[j*3+k][0]}**")
                                                st.write(record[j*3+k][1])
                        else:
                            if not entity.get('contents'):
                                with st.spinner("Reading files..."):
                                    entity['contents'] = client.execute(read_file.sync, entity['workspace'], entity['uid'], decode=False)
                            if (entity.get('filetype') or "").startswith('image'):
                                st.image(entity['contents'])
                            elif (entity.get('filetype') or "").startswith('audio'):
                                st.audio(entity['contents'])
                            elif (entity.get('filetype') or "").startswith('video'):
                                st.video(entity['contents'])
                            elif (entity.get('filetype') or "").startswith('text'):
                                st.write(entity['contents'].decode('utf-8'))
                            else:
                                raise RuntimeError()
                    except:
                        st.markdown("_Cannot natively display the contents of this file._")   

def show_proposals_widget(proposals, index):
    cols = st.columns(4)
    for i, proposal in enumerate(proposals):
        with cols[i%4]:
            proposal(key="_proposal_" + str(index) + ":" + str(i))

def open_entities_set_widget(entities):
    if st.button('↗️ Open Selected Entities (' + str(len(entities)) + ')', key="_open_entity_set", disabled=(len(entities)==0)):
        entities = [st.session_state['input']['entities'][i] for i in list(entities.index)]
        temp_entities = [e for e in entities if not e['uid']]
        valid_entities = [e for e in entities if e['uid']]
        entities_to_open = [e['original_record'] for e in valid_entities]
        for entity in temp_entities:
            temp_uuid = str(uuid.uuid4())
            entities_to_open.append({
                **{k: v for k, v in entity['original_record'].items()},
                'entity_id': temp_uuid,
                'entity_type': entity['entity_type'],
                'os_entity_uid': temp_uuid,
                'os_workspace': "draft",
                'entity_label': entity['name'],
                'os_item_name': entity['name']
            })
        temp_set = {
                    "entity_id": "temporary",
                    "entity_type": "temporary",
                    "os_entity_uid": "temporary",
                    "os_workspace": "draft",
                    "os_item_content": {
                        "entities": entities_to_open
                }
        }
        os_open(temp_set, openWith='record-viewer')

@st.cache_resource
def get_embed_model():
    return SentenceTransformer('paraphrase-multilingual-MiniLM-L12-v2')

@impersonating_running_user()
@dev_mode(os.environ.get('OS_DEV_MODE'))
def initialize(client):
    nltk.download('punkt')
    with open(os.path.join(os.getcwd(), "models_config.json"), "r") as file:
        st.session_state['config'] = json.loads(file.read())
    st.session_state['prompts_path'] = os.path.join(os.getcwd(), "prompts")
    st.session_state['openai_request_manager'] = AsyncTaskManager.get_handler('openai_request')
    st.session_state['session_id'] = SessionCallbackManager.get_handler().register_session(
        on_session_end=lambda: st.session_state['openai_request_manager'].cancel(st.session_state['session_id'])
    )
    with open("spinner_lottie.json", 'r') as f:
        spinner_lottie = json.loads(f.read())
    st.session_state['input'] = {
        'spinner_lottie': spinner_lottie,
        'workspaces': None,
        'entities': None,
        'ontology': client.execute(fetch_ontology_data.sync)
    }                                
    st.session_state['state'] = {
        'entities_df': None,
        'standard_columns': [],
        'last_question_final_response': None,
        'last_question_column_names': [],
        'last_question_relevant_entities': [],
        'client': AsyncOpenAI(api_key=OPENAI_TOKEN),
        'embed_model': None,
        'chat_history': [],
        'prev_chat_histories': [],
        'openai_request_show_progress_ui': False,
        'openai_request_task_data': None,
        'openai_request_other_data': None,
        'spinner_text': 'Answering in-progress...',
        'curr_widgets_page': 1,
        'context': ""
    }
    st.session_state['initialized'] = True

@impersonating_running_user()
@dev_mode(os.environ.get('OS_DEV_MODE')) 
def loop(client):
    hide_streamlit_header()
    if st.session_state['input']['workspaces'] is None:
        st.session_state['input']['workspaces'] = get_workspaces(client, st.session_state['input']['workspaces'])
    st.write("# 🤖 Ask a Question")
    st.write("Chat with your files!")
    if st.session_state['input']['entities'] is None:
        get_context_entities(client)
    if st.session_state['input']['entities'] is not None:
        shown_df = st.session_state['state']['entities_df']
        if st.session_state['state']['entities_df'] is None or len(st.session_state['state']['entities_df']) == 0:
            st.error("No entities could be read!")
            st.stop()
        with st.expander("Entities Details", expanded=True):
            filter_options = ["⭐️ Concept Type", "🏷️ Entity Label", "📃 Full Record", "🚨 Last Updated At", "🧑 Created By"]
            answers_columns = list(set(shown_df.columns).difference(set(st.session_state['state']['standard_columns'])))
            answers_filter_options =[CIRCLE_COLORS[i%len(CIRCLE_COLORS)] + " " + answers_columns[i] for i in range(len(answers_columns))]
            filter_options.extend(answers_filter_options)
            filter_by = st.multiselect("Filter entities by:", options=filter_options)
            if "⭐️ Concept Type" in filter_by:
                arrowcol, filtercol = st.columns([0.05, 0.95])
                with arrowcol:
                    st.write("↳")
                with filtercol:
                    shown_df = filter_by_concept_type_widget(shown_df, st.session_state['input']['ontology'])
            if "🚨 Last Updated At" in filter_by:
                arrowcol, filtercol = st.columns([0.05, 0.95])
                with arrowcol:
                    st.write("↳")
                with filtercol:
                    shown_df = filter_by_datetime_widget(shown_df, 'last_updated_at', "Timerange for 🚨 Last Updated At")
            if "🏷️ Entity Label" in filter_by:
                arrowcol, filtercol = st.columns([0.05, 0.95])
                with arrowcol:
                    st.write("↳")
                with filtercol:
                    shown_df = filter_by_string_regex_widget(shown_df, 'entity_label', "Regex for 🏷️ Entity Label")
            if "📃 Entity Label" in filter_by:
                arrowcol, filtercol = st.columns([0.05, 0.95])
                with arrowcol:
                    st.write("↳")
                with filtercol:
                    shown_df = filter_by_string_regex_widget(shown_df, 'full_record', "Regex for 📃 Full Record")
            if "🧑 Created By" in filter_by:
                arrowcol, filtercol = st.columns([0.05, 0.95])
                with arrowcol:
                    st.write("↳")
                with filtercol:
                    shown_df = filter_by_string_lowcardinality_widget(shown_df, 'created_by', "Name for 🧑 Author")
            for i, answer_filter in enumerate(answers_filter_options):
                if answer_filter in filter_by:
                    shown_df = filter_by_answer_widget(shown_df, answers_columns[i], "Values for " + answer_filter)
            def _on_change_data_editor(df, key, cols, curr_index):
                rows_to_change = st.session_state[key]['edited_rows']
                for col in cols:
                    rows_to_change = {k: bool(v[col]) for k, v in rows_to_change.items()}
                    rows_to_change = {curr_index[k]: v for k, v in rows_to_change.items()}
                    df[col].update(rows_to_change)
            def _answers_to_numbers(serie):
                answers_to_numbers = {
                    'Yes': 0,
                    'Maybe': 1,
                    'No': 2,
                    'Unknown': 3
                }
                return serie.apply(lambda x: answers_to_numbers.get(x['answer'], 3))
            if st.session_state['state']['last_question_column_names']:
                shown_df = shown_df.sort_values(st.session_state['state']['last_question_column_names'], key=_answers_to_numbers, ascending=True)
            col1, col2, _ = st.columns(3)
            with col1:
                if st.button("Select All"):
                    shown_df['is_selected'] = True
                    st.session_state['state']['entities_df']['is_selected'].update(shown_df['is_selected'])
            with col2:
                if st.button("Deselect All"):
                    shown_df['is_selected'] = False
                    st.session_state['state']['entities_df']['is_selected'].update(shown_df['is_selected'])
            shown_df_for_display = shown_df.copy()
            for i, col_name in enumerate(answers_columns):
                shown_df_for_display[col_name] = shown_df_for_display[col_name].apply(lambda x: x['answer'] + (", " + x['explanation'] if x['explanation'] else ""))
            st.data_editor(shown_df_for_display, use_container_width=True, hide_index=True, disabled=list(set(shown_df.columns).difference(set(['is_selected']))),
                            column_config={
                                'is_selected': st.column_config.CheckboxColumn('✅', width='small'),
                                'entity_uid': None,
                                'entity_type': st.column_config.ListColumn('type ⭐️', width='small'),
                                'entity_label': st.column_config.TextColumn('label ✏️', width='small'),
                                'full_record': st.column_config.TextColumn('full record 📃', width='small'),
                                'last_updated_at': st.column_config.DatetimeColumn('last updated at 🚨', width='small'),
                                'created_by': st.column_config.TextColumn('created by 🧑', width='small'),
                                **{col_name: st.column_config.TextColumn(answers_filter_options[i], width='small')for i, col_name in enumerate(answers_columns)}
                            },
                            key="_entities_df", on_change=_on_change_data_editor,
                            kwargs={'cols': ['is_selected'], 'key': "_entities_df", "df": st.session_state['state']['entities_df'], 'curr_index': shown_df.index})
            open_entities_set_widget(shown_df[shown_df['is_selected']==True])
        with st.expander("Add Context Knowledge", expanded=False):
            col1, col2 = st.columns([0.3, 0.7])
            with col1:
                os_dropzone(key="_context_entities_dropzone", label="Drop Records to add to Context")
            with col2:
                records = os_result(key="_context_entities_dropzone")
                st.write("Records (" + str(0 if not records else len(records)) + ")")
                if not records:
                    records = []
                st.json(records, expanded=False)
            st.session_state['state']['context'] = st.text_area("Textual Context", label_visibility='collapsed')
            if records and len(records) > 0:
                st.session_state['state']['context'] += json_as_text(records)
        user_input = st.chat_input("Type your message:", key="_user_prompt")
        if user_input:
            st.session_state['state']['spinner_text'] = 'Answering in-progress...'
            handle_chat("_user_prompt", shown_df[shown_df['is_selected']==True])
        for i in range(len(st.session_state['state']['chat_history'])):
            chat = st.session_state['state']['chat_history'][i]
            if chat['role'] in ['user', 'assistant', 'error']:
                chat_message_container = st.chat_message(name=chat['role'])
                with chat_message_container:
                    match chat['role']:
                        case 'assistant':
                            try:
                                st.session_state['state']['chat_history'][i]['content'] = st.write_stream(stream=chat['content'])
                                if isinstance(st.session_state['state']['chat_history'][i]['content'], list):
                                    st.session_state['state']['chat_history'][i]['content'] = "".join([str(elem) for elem in st.session_state['state']['chat_history'][i]['content']])
                            except StreamlitAPIException:
                                st.write(chat['content'])
                            if chat.get('#entities'):
                                show_sources_widget(chat['#entities'], client)
                            if chat.get('#proposals'):
                                show_proposals_widget(chat['#proposals'], i)
                        case 'error':
                            st.error(chat['content'])
                        case 'user':
                            user_input = chat.get('#original_user_input') or chat['content']
                            st.write(user_input)
                        case _:
                            st.write(chat['content'])
        if st.session_state['state']['openai_request_show_progress_ui']:
            col1, col2 = st.columns([0.035, 0.965])
            with col1:
                st_lottie(st.session_state['input']['spinner_lottie'], height=30, width=30)
            with col2:
                st.write(st.session_state['state']['spinner_text'])
            multiple_requests_progress_update()
 
if 'initialized' not in st.session_state or not st.session_state['initialized']:
    initialize()
if 'initialized' in st.session_state and st.session_state['initialized']:
    loop()