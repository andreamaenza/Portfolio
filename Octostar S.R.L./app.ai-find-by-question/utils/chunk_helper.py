from copy import copy

from .prompt_helper import count_tokens
from .params import MAX_CHUNK_LENGTH

def json_as_text(d, indent=4):
    def _recursive_json_as_text(d, curr_indent=0):
        spaces = " " * curr_indent
        if isinstance(d, dict):
            return "\n" + spaces + "\n".join([str(k) + ": " + _recursive_json_as_text(v, curr_indent + indent) for k, v in d.items()])
        elif isinstance(d, list):
            return "\n" + spaces + " ".join([_recursive_json_as_text(e, curr_indent + indent) for e in d])
        else:
            return str(d)
    if isinstance(d, dict):
        d = _recursive_json_as_text(d).strip()
    return d 

class ChunksGroup(object):
    def __init__(self, source_entity, callables):
        self.source_entity = source_entity
        assert('base' in callables)
        self.chunks = {k: {'data': None, 'fetcher': v} for k, v in callables.items()}
        self.get_chunks('base') # preload
        self.metadata = ({
            'name': self.source_entity['name'],
            'uid': self.source_entity['uid'],
            'entity_type': self.source_entity['entity_type']
        })
        if self.source_entity.get('filetype'):
            self.metadata['filetype'] = self.source_entity['filetype']
        
    def get_chunks(self, type):
        if type not in self.chunks:
            raise ValueError("Object does not have chunks of type " + str(type) + "!")
        if self.chunks[type].get('data') is None:
            self.chunks[type]['data'] = self.chunks[type]['fetcher'](type, self)
        return self.chunks[type]['data']

class ChunkData(object):
    def __init__(self, type, parent, content, metadata={}):
        self.type = type
        self.chunks_data = parent
        self.content = content
        self.metadata = metadata
        self.content_tokens_n = count_tokens(content)
        
    def build_dummy(type, chunks_group):
        return [ChunkData(type, chunks_group, "Hello world!", {'page_n': '0'})]
    
    def pack_in_chunks(texts_list):
        chunks = []
        curr_length = 0
        curr_chunk = ""
        texts_list = copy(texts_list)
        while texts_list:
            text = texts_list.pop(0)
            if len(text) > MAX_CHUNK_LENGTH:
                texts_list.insert(0, text[MAX_CHUNK_LENGTH:])
                text = text[:MAX_CHUNK_LENGTH]
            curr_length += len(text)
            if curr_length > MAX_CHUNK_LENGTH:
                chunks.append(curr_chunk)
                curr_chunk = text
                curr_length = len(text)
            else:
                curr_chunk += text
        if curr_chunk:
            chunks.append(curr_chunk)
        return chunks
    
class NotChunkedChunkData(ChunkData):
    def __init__(self, type, parent, content, custom_handler, metadata={}):
        self.type = type
        self.chunks_data = parent
        self.content = content
        self.metadata = metadata
        self.content_tokens_n = 0
        self.custom_handler = custom_handler