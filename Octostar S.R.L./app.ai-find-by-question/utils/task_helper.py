from enum import Enum

def recognize_task(user_input, embed_model):
    #user_input_embedding = embed_model.encode([user_input], convert_to_tensor=True).cpu().numpy()
    #distances = cdist(user_input_embedding, [emb['embedding'] for emb in all_embeddings], "cosine")[0]
    return TaskType.SIMPLE_QUESTION

class TaskType(Enum):
    SIMPLE_QUESTION = 0

class TaskWorkflow(object):
    expected_steps = []
    
    def __init__(self, task_type, steps, **kwargs):
        self.task_type = task_type
        self.steps = steps
        self.kwargs = kwargs
        self.output = None
        self.output_applied_flags = []
    
    async def compute_response(self):
        message_stream = self.steps[0].parsed['content']
        output = ""
        async for d in message_stream:
            output += d or ""
        self.output = {
            'content': (c for c in output),
            'role': 'assistant'
        }
        
    def get_prompts(self):
        return []
    
    def expand_user_question(self, user_input, client, **kwargs):
        return None
    
    def apply_task_output_incremental(self, session_state, **kwargs):
        session_state['state']['chat_history'].append(self.output)
    
    def build_context_explanation(self, session_state, **kwargs):
        explanation_text = None
        proposals_text = None
        proposals = []
        return explanation_text, proposals_text, proposals

class TaskWorkflowStep(object):
    def __init__(self, task_type, steps_names, chunks, prompts, as_stream, as_json, **kwargs):
        self.task_type = task_type
        self.steps_names = steps_names
        self.chunks = chunks
        self.response = None
        self.parsed = None
        self.as_stream = as_stream
        self.as_json = as_json
        self.prompts = prompts
        self.kwargs = kwargs
        self.given_up = False
        
    async def parse_response(self):
        self.parsed = {
            'content': self.response,
            'role': 'assistant'
        }

task_to_expected_prompt_types = {
    TaskType.SIMPLE_QUESTION: ['question_summary', 'answers', 'answer_summary']
}