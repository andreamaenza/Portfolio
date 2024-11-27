import filetype
import mimetypes
mimetypes.init()
mimetypes.add_type("text/csv", ".csv") # Fix weird bug with .csv not being recognized
import json
from typing import TypedDict, List
import requests
import os
from copy import deepcopy
import streamlit as st
import traceback

from streamlit_octostar_research.desktop import get_context
from octostar.utils.ontology import query_ontology
from octostar.utils.workspace import read_file

class ContinueException(Exception):
    def __init__(self, context_validity, message=None):
        self.message = message
        self.context_validity = context_validity
        super().__init__(self.message)

class FileData(TypedDict, total=False):
    contents: bytes
    workspace: str
    uid: str
    entity_type: str
    name: str
    mime_type: str
    recognized_type: str
    detected_language: str
    is_unsupported_type_error: bool
    is_inconsistent_type_warning: bool
    is_invalid_contents: bool
    metadata: dict
    transcription: dict
    transcription_entities: list
    translation: dict
    translation_entities: list
    selected_indices: List[int]

def index_doc(text, metadata, entities, os_entity_uid):
    metadata = deepcopy(metadata)
    headers = {
        'accept': 'application/json',
        'Content-Type': 'application/json',
    }
    if 'dc:creator' not in metadata:
        metadata['dc:creator'] = ""
    if not entities:
        entities = []
    body = {
        'os_entity_uid': os_entity_uid,
        'text': text.decode("utf-8"),
        'metadata': {
            **metadata,
            'ner:entities': entities,
            'Content-Type': ['application/json']
        }
    }
    response = requests.post(os.environ['INDEX_API_ENDPOINT'] + "/index/", headers=headers, json=body)
    if response.status_code != 200:
        raise ConnectionError(response.__dict__)

def recognize_filetype(file, filename):
    supported_types = ["audio"]
    from_name_guess, _ = mimetypes.guess_type(filename)
    from_file_guess = filetype.guess(file)
    if from_file_guess:
        from_file_guess = from_file_guess.mime
    is_unsupported = False
    is_inconsistent = False
    recognized_filetype = None
    if not from_file_guess and not from_name_guess:
        is_unsupported = True
        recognized_filetype = "unknown"
    elif not (from_file_guess and from_name_guess):
        recognized_filetype = from_file_guess or from_name_guess
    elif from_file_guess.split("/", 1)[0] != from_name_guess.split("/", 1)[0]:
        recognized_filetype = from_file_guess
        is_inconsistent = True
    elif from_file_guess.split("/", 1)[-1] != from_name_guess.split("/", 1)[-1]:
        recognized_filetype = from_name_guess
    else:
        recognized_filetype = from_name_guess
    if recognized_filetype.split("/")[0] not in supported_types:
        is_unsupported = True
    return recognized_filetype, is_unsupported, is_inconsistent

def get_context_files(client):
    context = get_context()
    try:
        if not context:
            raise ContinueException(context_validity="empty")
        else:
            st.session_state['input']['files'] = []
            if context['record']['entity_type'] == 'os_folder':
                files_entities = client.execute(query_ontology.sync, f"SELECT * FROM dtimbr.os_file WHERE os_parent_folder='{context['record']['os_entity_uid']}'")
            else:
                files_entities = [context['record']]
            for file in files_entities:
                new_file = FileData()
                new_file['name'] = file['entity_label']
                new_file['workspace'] = file['os_workspace']
                new_file['uid'] = file['os_entity_uid']
                new_file['entity_type'] = file['entity_type']
                new_file['mime_type'] = file['os_item_content_type']
                new_file['selected_indices'] = list()
                new_file['detected_language'] = None
                try:
                    new_file['contents'] = client.execute(read_file.sync, file['os_workspace'], file['os_entity_uid'],
                                                            decode=False)
                    new_file['metadata'] = parse_context_metadata(file['os_item_content'])
                    recognized_type, is_unsupported, is_inconsistent = recognize_filetype(new_file['contents'], new_file['name'])
                    new_file['recognized_type'] = recognized_type
                    new_file['is_inconsistent_type_warning'] = is_inconsistent
                    new_file['is_unsupported_type_error'] = is_unsupported
                    new_file['is_invalid_contents'] = False
                except:
                    new_file['is_invalid_contents'] = True
                st.session_state['input']['files'].append(new_file)
            st.rerun()
    except Exception as e:
        if not isinstance(e, ContinueException):
            print(f"Exception occurred: {e}")
            print(f"Traceback: {traceback.format_exc()}")
            raise e
        file_upload = st.file_uploader("Choose a file", accept_multiple_files=True)
        if file_upload:
            st.session_state['input']['files'] = []
            if not isinstance(file_upload, list):
                file_upload = [file_upload]
            for file in file_upload:
                new_file = FileData()
                new_file['workspace'] = None
                new_file['uid'] = None
                new_file['entity_type'] = None
                new_file['mime_type'] = None
                new_file['metadata'] = dict()
                new_file['selected_indices'] = list()
                new_file['detected_language'] = None
                try:
                    new_file['name'] = file.name
                    new_file['contents'] = file.getvalue()
                    recognized_type, is_unsupported, is_inconsistent = recognize_filetype(new_file['contents'], new_file['name'])
                    new_file['recognized_type'] = recognized_type
                    new_file['is_inconsistent_type_warning'] = is_inconsistent
                    new_file['is_unsupported_type_error'] = is_unsupported
                    new_file['is_invalid_contents'] = False
                except:
                    new_file['is_invalid_contents'] = True
                st.session_state['input']['files'].append(new_file)
            st.rerun()
            
def parse_context_metadata(data):
    if not data:
        return dict()
    elif isinstance(data, dict):
        return data
    else:
        try:
            return json.loads(data)
        except json.JSONDecodeError:
            return dict()