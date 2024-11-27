import pandas as pd
import re
import json

from .task_helper import TaskWorkflowStep, TaskWorkflow
from .model_helper import send_single_request_async, asyncio_run_wrapper
from .params import MessageType

def concat_generator(generators, sep="\n"):
    for generator in generators:
        try:
            while True:
                yield next(generator)
        except StopIteration:
            yield sep

def parse_string_as_list(input_string):
    import re
    pattern = r'(?:"([^"]*)"|([^\s",\[\]]+))'
    matches = re.finditer(pattern, input_string)
    results = []
    for match_obj in matches:
        item = match_obj.group(1) if match_obj.group(1) is not None else match_obj.group(2)
        results.append(item)
    return results

def uniquify_col_name(new_col_name, col_names):
    clean_col_name = " ".join(re.sub("[^0-9A-Za-z]+", " ", new_col_name).split())
    new_col_name = clean_col_name
    i = 1
    while new_col_name in [c.rsplit("?", 1)[0] for c in col_names]:
        new_col_name = clean_col_name + "_" + str(i)
        i += 1
    new_col_name += "?"
    return new_col_name 

class SimpleQuestionTaskWorkflow(TaskWorkflow):
    expected_steps = ['question_summary', 'answers', 'answers_summary']
    
    def get_prompts(self):
        prompts = []
        prompt = '''
These are the entities:
--- BEGIN ENTITIES ---
{{entities}}
--- END ENTITIES ---'''.strip()
        prompts.append(
            {
            'role': 'system',
            'content': prompt,
            '#type': MessageType.USER_ENTITIES.value
        })
        prompt = '''
Find which of the above entities provide information relevant to the user question.
Provide your answer to the user question as a json with the following format:
schema:
    question_summary:
        type: string
        description: A two word summary of the user question.
    chat_answer:
        type: string
        description: A descriptive explanation to answer the user question in one or more sentences, mentioning which entities (by label, never by number) provide info relevant to the question and what information they provide. Do NOT use lists.
    answers:
        type: array
        items:
            type: object
            properties:
                entity_n:
                    type: integer
                    description: The entity number
                contains_info:
                    type: string
                    enum: [
                        YES,
                        NO,
                        MAYBE
                    ]
                    description: Whether the entity has information, names or properties relevant to the user question, even if indirectly or just as a mention.
                    Answer MAYBE if some info relevant to the user question can be inferred, but there is no explicit answer to the user's question.
                    Try to answer "YES" for as many entities as possible, even if the connection is weak or it is an indirect information. Look carefully not only
                    at the file contents, but also at their metadata, names or filenames, etcetera.
                    You can make plausible conjectures regarding the information given to link it to the user's question.
                info:
                    type: string
                    description: A short, concise explanation to answer the user question in a single sentence, mentioning which info is relevant to the question and what information it provides. Do NOT use lists.
                    Do NOT include this field if the above answer is NO.
        minItems: {{length}}
        maxItems: {{length}}
'''.strip()
        prompts.append(
            {
            'role': 'system',
            'content': prompt,
            '#type': MessageType.TASK_INSTRUCTIONS.value
        })
        return prompts
    
    def expand_user_question(self, user_input, client, **kwargs):
        prompt_chain = []
        if 'general_context' in kwargs and kwargs['general_context']:
            prompt_chain.append({
                'role': 'system',
                'content': kwargs['general_context']
            })
        prompt_chain.append({
            'role': 'assistant',
            'content': \
'''
An investigator is interfacing themselves with an LLM. There is a set of entities, each with a name, of which the investigator feeds the contents to the LLM. The LLM should to be able to look at the entities and find which of them answer the user question.
Please brainstorm words which can be associated with the user question, with a focus on things meaningful in an investigation. Take into consideration the system context for interpreting the user question. The words may include objects, abstract concepts, landmarks, events, people, signals, and so on.
Then improve and augment the user question, including the words above but keeping the original meaning of the question in mind and the fact that we are searching for this information in the given entities, so the LLM can look thoroughly at the entities and especially spot non-trivial connections.
Be also mindful the user question may use codewords or context-specific investigative knowledge or with meaning different from what you may expect, so always allow explicitly these possibilities in your augmented question.
Your output should be solely a JSON with fields "words", a list of about 20 words, and "question".
'''.strip()
        })
        prompt_chain.append({
            'role': 'user',
            'content': user_input
        })
        answer = asyncio_run_wrapper(send_single_request_async(client,
                                    TaskWorkflow(-1, [TaskWorkflowStep(-1, [], [],
        prompt_chain, True, True)])))
        answer = answer.output
        if isinstance(answer, dict) and answer['role'] == 'error':
            return None
        else:
            output = ""
            for d in answer['content']:
                output += d
            try:
                output = json.loads(output)
                return output['question'] + "\nHere is a list of example words to look out for: " +  " ".join(output['words']) + "."
            except:
                return None
        
    async def compute_response(self):
        error_responses = [r for r in self.steps if r.parsed.get('role') == 'error']
        valid_responses = [r for r in self.steps if r not in error_responses]
        if not valid_responses:
            self.output = {
                'role': 'error',
                'content': "No valid responses!",
                'type': MessageType.ERROR
            }
            return
        self.output = {
            'role': 'assistant'
        }
        response_df = pd.DataFrame(data=None, columns=['answer', 'explanation'])
        new_col_name = None
        answers = []
        answer = ""
        for response in valid_responses:
            if 'response_df' in response.parsed:
                response_df = pd.concat([response_df, response.parsed['response_df']])
            if 'new_col_name' in response.parsed:
                if not new_col_name:
                    new_col_name = response.parsed['new_col_name']
            if 'answer' in response.parsed:
                answers.append(response.parsed['answer'])
        response_df = response_df.sort_index()
        response_df = response_df.groupby(level=0).last()
        self.output['#response_df'] = response_df
        self.output['#new_col_name'] = new_col_name
        if answers:
            if len(answers) == 0:
                answer = (c for c in "")
            elif len(answers) == 1:
                answer = (c for c in answers[0])
            else:
                answer = await send_single_request_async(self.kwargs['client'],
                    TaskWorkflow(-1, [TaskWorkflowStep(-1, [], [],
                [{
                    'role': 'assistant',
                    'content': "Please summarize in a descriptive way the following user texts with a few sentences. Do NOT use lists. Consider the mentioned entities as a single set of entities. Do not mention the text itself, only the entities."
                }, {
                    'role': 'user',
                    'content': "\n\n".join(answers)
                }], True, False)]))
                answer = answer.output
                if answer['role'] == 'error':
                    # fallback to concat of previous answers
                    answer = (c for c in "\n".join(answers))
                else:
                    answer = answer['content']
        answers_by_types = response_df['answer'].value_counts().to_dict()
        pre_answer = "Among the entities there are "
        for i, pair in enumerate(answers_by_types.items()):
            answer_i, count_i = pair
            if i < len(answers_by_types.items())-2:
                pre_answer += str(count_i) + " " + answer_i + ", "
            elif i == len(answers_by_types.items())-2:
                pre_answer += str(count_i) + " " + answer_i + " and "
            elif i == len(answers_by_types.items())-1:
                pre_answer += str(count_i) + " " + answer_i + " "
        pre_answer += " which contain relevant information.\nIn summary, \n"
        pre_answer = (c for c in pre_answer)
        answer = concat_generator([pre_answer, answer])
        self.output['content'] = answer
    
    def _select_relevant_entities(self, session_state, answer_col):
        col_serie = session_state['state']['entities_df'][answer_col]
        col_serie = col_serie.apply(lambda x: x['answer'] in ['Yes', 'Maybe'])
        session_state['state']['entities_df']['is_selected'] = col_serie
    
    def apply_task_output_incremental(self, st_handler, **kwargs):
        if self.output and '#response_df' in self.output and '#new_col_name' in self.output and '#response_df' not in self.output_applied_flags and '#new_col_name' not in self.output_applied_flags:
            response_df = self.output['#response_df']
            col = self.output['#new_col_name']
            st_handler.session_state['state']['entities_df'][col] = [{} for _ in range(len(st_handler.session_state['state']['entities_df']))]
            st_handler.session_state['state']['entities_df'][col] = st_handler.session_state['state']['entities_df'].apply(lambda x: {'answer': response_df['answer'].get(x.name, 'Unknown'), 'explanation': response_df['explanation'].get(x.name, '')}, axis=1)
            st_handler.session_state['state']['last_question_column_names'] = list([col])
            st_handler.session_state['state']['last_question_relevant_entities'] = [st_handler.session_state['input']['entities'][i] for i in st_handler.session_state['state']['entities_df'][col][st_handler.session_state['state']['entities_df'][col].apply(lambda x: x['answer']).isin(['Yes', 'Maybe'])].index.tolist()]
            self._select_relevant_entities(st_handler.session_state, col)
            self.output_applied_flags.append('#response_df')
            self.output_applied_flags.append('#new_col_name')
            st_handler.session_state['state']['spinner_text'] = 'Table ready! Summarizing...'
            st_handler.rerun()
        if self.output and 'content' in self.output and 'content' not in self.output_applied_flags:
            st_handler.session_state['state']['last_question_final_response'] = self.output['content']
            self.output_applied_flags.append('content')
            st_handler.rerun()
    
    '''
    def build_context_explanation(self, session_state, **kwargs):
        chunks = [step.chunks for step in self.steps]
        chunks = [item for sublist in chunks for item in sublist]
        answer_col = self.output['#new_col_name']
        explanation_text = "My answer is based"
        explanations = []
        proposals_text = []
        proposals = []
        if all(c.type == 'base' for c in chunks):
            explanations.append("only on an overview of these entities, such as their names and types. I did not look into the attachments or the full metadata for these entities.")
            if (session_state['state']['entities_df'][answer_col] == "Maybe").any():
                proposals_text.append("would you like me to perform a deeper scan on the uncertain entities?")
                proposals.append(lambda key: st.button("🚀 Launch a deep scan on **Maybe**", key=key))
        elif any(c.type == 'base' for c in chunks):
            explanations.append("on basilar info about the entities, such as their names and types")
        for chunk_type in set([c.type for c in chunks]):
            match chunk_type:
                case "base":
                    pass
                case "record":
                    explanations.append("on the full record data for the entities")
                case "content":
                    explanations.append("on the file contents of the entities")
                case "text":
                    explanations.append("on the textual contents extracted from the entities")
                case _:
                    chunk_type_pretty = " ".join([w.capitalize() for w in chunk_type.split()])
                    explanations.append(f"on the {chunk_type_pretty} of the entities")
        if len(explanations) == 1:
            explanation_text += " " + explanations[0]
        else:
            explanation_text += ":\n" + "".join(["\n* " + expl for expl in explanations])
        if (session_state['state']['entities_df'][answer_col].isin(["Yes", "Maybe"])).any():
            proposals_text.append("would you like me to filter the table to those entities answering your question?")
            proposals.append(lambda key: st.button("✅ Select **Yes** + **Maybe** entities", key=key, on_click=lambda: self._select_relevant_entities(session_state, answer_col)))
        proposals_text = " Or ".join(proposals_text).capitalize()
        return explanation_text, proposals_text, proposals
    '''
    
class SimpleQuestionTaskWorkflowStep(TaskWorkflowStep):
    async def parse_response(self):
        if isinstance(self.response, dict):
            self.parsed = self.response
            return
        self.parsed = {
            'role': 'assistant'
        }
        output = ""
        async for delta in self.response:
            output += delta
        output = json.loads(output)
        if 'question_summary' in self.steps_names:
            new_col_name = uniquify_col_name(output['question_summary'], self.kwargs['existing_columns'])
            self.parsed['new_col_name'] = new_col_name
        if 'answers' in self.steps_names:
            valid_responses = ["Yes", "No", "Maybe"]
            response_list = ['Unknown'] * len(self.kwargs['entities_index'])
            explanation_list = [''] * len(self.kwargs['entities_index'])
            for entry in output['answers']:
                response_list[int(entry['entity_n'])] = entry['contains_info'].lower().capitalize()
                if 'info' in entry:
                    explanation_list[int(entry['entity_n'])] = entry['info']
            response_list = pd.Series(response_list, index=self.kwargs['entities_index'])
            response_list[~response_list.isin(valid_responses)] = "Unknown"
            explanation_list = pd.Series(explanation_list, index=self.kwargs['entities_index'])
            response_df = pd.DataFrame(data=dict(answer=response_list, explanation=explanation_list), index=self.kwargs['entities_index'],
                                       columns=['answer', 'explanation'])
            self.parsed['response_df'] = response_df
        if 'answers_summary' in self.steps_names:
            self.parsed['answer'] = output['chat_answer']