
import tiktoken
import streamlit as st
import binpacking
from copy import copy, deepcopy
import re
import logging
logger = logging.getLogger(__name__)

from .task_helper import TaskType
from .simple_question_workflow import SimpleQuestionTaskWorkflow, SimpleQuestionTaskWorkflowStep
from .params import OPENAI_MODEL, SAFE_TOKENS_MARGIN, MessageType

def prepend_base_instructions(base_instructions, chat_history=None):
    if not chat_history:
        chat_history = []
    if not list(filter(lambda x: x['#type'] == MessageType.BASE_INSTRUCTIONS.value, chat_history)):
        base_instructions_txt = base_instructions
        chat_history.insert(0, {'role': 'system', '#type': MessageType.BASE_INSTRUCTIONS.value, 'content': base_instructions_txt, '#tokens_n': count_tokens(base_instructions_txt)})
    return chat_history

def prepend_general_context(chat_history, context=None):
    context_ids = [i for i in range(len(chat_history)) if chat_history[i].get('#type', -1) == MessageType.GENERAL_CONTEXT.value]
    if context_ids:
        for context_id in context_ids:
            chat_history.pop(context_id)
    if context:
        context_txt = "Please answer all questions according to this context with highest priority, when applicable.\n" + context
        context_element = {'role': 'system', 'content': context_txt, '#type': MessageType.GENERAL_CONTEXT.value, '#tokens_n': count_tokens(context_txt)}
        chat_history.insert(1, context_element)
    return chat_history

def count_tokens(text):
    return len(tiktoken.get_encoding(st.session_state['config'][OPENAI_MODEL]['tiktoken']).encode(text))

def limit_tokens(text, max_tokens_n):
    encoded = tiktoken.get_encoding(st.session_state['config'][OPENAI_MODEL]['tiktoken']).encode(text)
    if len(encoded) > max_tokens_n:
        encoded = encoded[:max_tokens_n]
    return tiktoken.get_encoding(st.session_state['config'][OPENAI_MODEL]['tiktoken']).decode(encoded)

'''
def reduce_messages(history):
    type_priority = {
        MessageType.BASE_INSTRUCTIONS.value: 1, # keep at least 1 chunk for this message type
        MessageType.GENERAL_CONTEXT.value: 1,
        MessageType.USER_QUESTION.value: 1,
        MessageType.CHATBOT_RESPONSE.value: 0,
        MessageType.CHATBOT_ENTITIES_REFERENCE.value: 1 # remove messages bottom-to-top from this list
    }
    original_valid_messages = [elem for elem in history if elem['#type'] in type_priority]
    curr_type_priority = len(type_priority)-1
    curr_type_messages_n = None
    valid_messages = copy(original_valid_messages)
    failed = False
    for valid_message in valid_messages:
        if not valid_message.get('#tokens_n'):
            valid_message['#tokens_n'] = count_tokens(valid_message['content'])
    tokens_approx_length = sum([elem['#tokens_n'] for elem in valid_messages])
    while tokens_approx_length*(1+SAFE_TOKENS_MARGIN) > st.session_state['config'][OPENAI_MODEL]['context']:
        skip = False
        if not curr_type_messages_n:
            curr_type_messages_n = len(list(filter(lambda x: x['#type'] == curr_type_priority, valid_messages)))
        if curr_type_messages_n <= type_priority[curr_type_priority]:
            skip = True
        if not skip:
            next_to_remove = next((i for i in range(len(valid_messages)) if valid_messages[i]['#type'] == type_priority[curr_type_priority]), None)
        else:
            next_to_remove = None
        if not next_to_remove:
            if curr_type_priority == 0:
                failed = True
                break
            else:
                curr_type_priority = max(0, curr_type_priority-1)
        next_to_remove = valid_messages.pop(next_to_remove)
        curr_type_messages_n -= 1
        tokens_approx_length -= next_to_remove['#tokens_n']
    if failed or sum([elem['#tokens_n'] for elem in valid_messages]) == 0:
        raise ValueError("Prompt overflow!")
    else:
        return_messages = valid_messages
    return [{k:v for k, v in elem.items() if not k.startswith('#')} for elem in return_messages]
'''

def expand_prompt_schemas(prompts, simple=False):
    for prompt in prompts:
        if not isinstance(prompt['content'], str):
            prompt['content'] = prompt['content'].build(schema_only=simple)
    return prompts

def build_prompts(client, history, indexed_entities, entities_df, task, user_input, max_tokens_per_prompt, max_entities_per_prompt=100, deep_analysis=True):
    def _get_empty_prompt(prompt):
        replacements = [
            ("\{\{length\}\}", str(max_entities_per_prompt)),
            ("\{\{.*\}\}", "")
        ]
        for repl in replacements:
            prompt = re.sub(repl[0], repl[1], prompt)
        return prompt
    def _get_filled_prompt(prompt, vars, vars_tokens_n):
        added_tokens_n = 0
        for var, repl in vars.items():
            prompt, n_replaces = re.subn("\{\{" + var + "\}\}", re.escape(repl), prompt)
            added_tokens_n += vars_tokens_n[var] * n_replaces
        return prompt, added_tokens_n
    match task:
        case TaskType.SIMPLE_QUESTION:
            workflow = SimpleQuestionTaskWorkflow(task, None, client=client)
            prompt_types = SimpleQuestionTaskWorkflow.expected_steps
        case _:
            raise ValueError("Unknown task type!")
    general_context = [c['content'] for c in history if c.get('#type', -1) == MessageType.GENERAL_CONTEXT.value]
    if general_context:
        general_context = general_context[-1]
    else:
        general_context = None
    #improved_user_prompt = workflow.expand_user_question(user_input, client, general_context=general_context)
    #logging.error(improved_user_prompt)
    #improved_user_prompt = improved_user_prompt or user_input
    user_prompt = {
        'role': 'user',
        'content': user_input, #improved_user_prompt,
        '#original_user_input': user_input,
        '#type': MessageType.USER_QUESTION.value,
        '#tokens_n': count_tokens(user_input) #count_tokens(improved_user_prompt)
    }
    
    for message in history:
        if '#tokens_n' not in message:
            message['#tokens_n'] = count_tokens(message['content'])
    history_tokens_n = sum(m['#tokens_n'] for m in history + [user_prompt])
    ## TODO: Calculate this based on the output schema
    output_tokens_n = max_entities_per_prompt * 20
    entities_number = "{i}"
    entities_number_n = count_tokens(entities_number.format(i=max_entities_per_prompt-1))
    entities_sep = "\n---ENTITY " + entities_number + "---\n"
    entities_sep_n = count_tokens(entities_sep.format(i=max_entities_per_prompt-1))
    task_prompts = workflow.get_prompts()
    prompt_tokens_n = [count_tokens(_get_empty_prompt(prompt['content'])) for prompt in task_prompts]
    max_tokens_per_entity = max_tokens_per_prompt*(1-SAFE_TOKENS_MARGIN) - sum(prompt_tokens_n) - history_tokens_n - output_tokens_n
    entities_txt = {}
    entities_tokens = {}
    entities_chunks = {}
    for indexed_entity in indexed_entities:
        idx = indexed_entity[0]
        entity = indexed_entity[1]
        entity_txt = ""
        chunks = []
        chunks.extend(entity['chunks'].get_chunks('base'))
        chunks.extend(entity['chunks'].get_chunks('record'))
        chunks.extend(entity['chunks'].get_chunks('metadata'))
        chunks.extend(entity['chunks'].get_chunks('text'))
        content_tokens_n = sum(c.content_tokens_n for c in chunks)
        tokens_n = int(min(content_tokens_n, max_tokens_per_entity - entities_sep_n))
        entity_txt = "".join(c.content for c in chunks)
        if content_tokens_n > tokens_n:
            entity_txt = limit_tokens(entity_txt, tokens_n)
        entity_txt = entity_txt.strip()
        entities_txt[idx] = entity_txt
        entities_tokens[idx] = tokens_n + entities_sep_n
        entities_chunks[idx] = chunks
    bins = [{}] + binpacking.to_constant_volume(entities_tokens, max_tokens_per_prompt)
    limited_bins = []
    for bin in bins:
        if len(bin) == 0:
            limited_bins.append(bin)
            continue
        bin = list(bin.items())
        sub_bins = [dict(bin[i:i + max_entities_per_prompt]) for i in range(0, len(bin), max_entities_per_prompt)]
        limited_bins.extend(sub_bins)
    binned_task_prompts = []
    binned_tokens = []
    binned_indices = []
    binned_chunks = []
    for bin in limited_bins:
        index = list(bin.keys())
        this_entities_txt = [entities_txt[idx] for idx in index]
        this_entities_txt = list(map(lambda e: entities_sep.format(i=e[0]) + e[1], enumerate(this_entities_txt)))
        this_entities_txt = "".join(this_entities_txt)
        this_entities_chunks = [entities_chunks[idx] for idx in index]
        this_entities_chunks = [item for sublist in this_entities_chunks for item in sublist]
        new_task_prompts = deepcopy(task_prompts)
        added_tokens_n = []
        for i in range(len(new_task_prompts)):
            new_content, this_added_tokens_n = _get_filled_prompt(
                new_task_prompts[i]['content'], {
                    'entities': this_entities_txt,
                    'length': str(len(bin))
                },
                {
                    'entities': sum(bin.values()),
                    'length': entities_number_n
                }
            )
            new_task_prompts[i]['content'] = new_content
            added_tokens_n.append(this_added_tokens_n)
        binned_tokens.append(added_tokens_n)
        binned_task_prompts.append(new_task_prompts)
        binned_indices.append(index)
        binned_chunks.append(this_entities_chunks)
    empty_context_prompts = [
        {**binned_task_prompts[0][j], '#tokens_n': prompt_tokens_n[j] + binned_tokens[0][j]} for j in range(len(binned_task_prompts[0]))
    ]
    context_prompts = [[
        {**binned_task_prompts[i][j], '#tokens_n': prompt_tokens_n[j] + binned_tokens[i][j]} for j in range(len(binned_task_prompts[i]))
    ] for i in range(1, len(binned_task_prompts))]
    full_prompts = [history + context + [user_prompt] for context in context_prompts]
    logging.error(full_prompts)
    full_prompts = [expand_prompt_schemas([copy(prompt) for prompt in prompts], False) for prompts in full_prompts]
    steps = None
    match task:
        case TaskType.SIMPLE_QUESTION:
            steps = [SimpleQuestionTaskWorkflowStep(task, prompt_types, binned_chunks[i+1], full_prompts[i], True, True,
                                                    entities_index=binned_indices[i+1],
                                                    existing_columns=entities_df.columns) for i in range(len(full_prompts))]
        case _:
            raise ValueError("Unknown task type!")
    workflow.steps = steps
    simple_prompts = expand_prompt_schemas(history + empty_context_prompts + [user_prompt], True)
    return workflow, simple_prompts