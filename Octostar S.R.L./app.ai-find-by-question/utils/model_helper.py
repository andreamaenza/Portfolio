import streamlit as st
import asyncio
import openai
import random
import traceback
import logging
logger = logging.getLogger(__name__)

from streamlit_octostar_utils.threading.async_task_manager import AsyncTaskManager

from .params import OPENAI_MODEL, MessageType

def asyncio_run_wrapper(coroutine):
    '''
    Ensures to fetch or create an asyncio event loop before running a coroutine.
    Will not work if there's already an event loop which is running, use await in that case
    (since running a task synchronously in that case would mean running it from
    the coroutine using the same event loop, which would cause a deadlock).
    '''
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        try:
            loop = asyncio.get_event_loop()
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
    if not loop.is_running():
        return loop.run_until_complete(coroutine)
    else:
        raise RuntimeError("Event loop is already running!")

def openai_response_as_async_stream(response):
    async def _yield_openai_stream(response):
        async for d in response:
            yield d.choices[0].delta.content or ""
    async def _yield_openai_message(response):
        message = await response.choices[0].message
        for c in message:
            yield c or ""
    if isinstance(response, openai.AsyncStream):
        return _yield_openai_stream(response)
    else:
        return _yield_openai_message(response)

async def send_single_request_async(client, single_step_workflow):
    response = None
    try:
        response = await client.chat.completions.create(
            model=OPENAI_MODEL,
            messages=single_step_workflow.steps[0].prompts,
            max_tokens=500,
            stream=single_step_workflow.steps[0].as_stream,
            response_format={"type": "json_object"} if single_step_workflow.steps[0].as_json else None
        )
        single_step_workflow.steps[0].response = openai_response_as_async_stream(response)
        await single_step_workflow.steps[0].parse_response()
    except Exception as e:
        single_step_workflow.steps[0].response = {
            'role': 'error',
            'content': f"An error occurred: {str(e)}",
            '#traceback': traceback.format_exc(),
            '#type': MessageType.ERROR.value
        }
        single_step_workflow.steps[0].parsed = single_step_workflow.steps[0].response
    await single_step_workflow.compute_response()
    return single_step_workflow

def send_multiple_requests_as_thread(client, workflow):
    def _send_requests_task(task_info, session_id, client, workflow):
        async def _send_request_task(await_time, step_obj, i):
            await asyncio.sleep(await_time)
            response = None
            try:
                response = await client.chat.completions.create(
                    model=OPENAI_MODEL,
                    messages=step_obj.prompts,
                    max_tokens=500,
                    stream=step_obj.as_stream,
                    response_format={"type": "json_object"} if step_obj.as_json else None
                )
                step_obj.response = openai_response_as_async_stream(response)
                await step_obj.parse_response()
            except Exception as e:
                step_obj.response = {
                    'role': 'error',
                    'content': f"An error occurred: {str(e)}",
                    '#traceback': traceback.format_exc(),
                    '#type': MessageType.ERROR.value
                }
                step_obj.parsed = step_obj.response
            return i, step_obj
        async def _gather_responses(workflow, max_attempts=3):
            backoff_time = lambda ca: random.uniform(0, 1) + 2**ca
            curr_attempt = 0
            tasks_to_do = [_send_request_task(backoff_time(curr_attempt), workflow.steps[i], i) for i in range(len(workflow.steps))]
            while tasks_to_do and curr_attempt < max_attempts:
                next_tasks_to_do = []
                for future in asyncio.as_completed(tasks_to_do):
                    idx, step_obj = await future
                    if isinstance(step_obj.response, dict) and step_obj.response['role'] == 'error':
                        logger.error(step_obj.response)
                        next_tasks_to_do.append((step_obj, idx))
                    else:
                        workflow.steps[idx] = step_obj
                        task_info.output(AsyncTaskManager.TaskStatus.IN_PROGRESS, workflow)
                tasks_to_do = next_tasks_to_do
                if tasks_to_do:
                    tasks_to_do = [_send_request_task(backoff_time(curr_attempt), elem[0], elem[1]) for elem in tasks_to_do]
                    curr_attempt += 1
            if curr_attempt == max_attempts:
                for step in [s for s in workflow.steps if s.parsed['role'] == 'error']:
                    step.given_up = True
            task_info.output(AsyncTaskManager.TaskStatus.IN_PROGRESS, workflow)
            await workflow.compute_response()
        task_info.output(AsyncTaskManager.TaskStatus.IN_PROGRESS, workflow)
        asyncio_run_wrapper(_gather_responses(workflow))
        return workflow
    st.session_state['openai_request_manager'].submit(
        st.session_state['session_id'],
        _send_requests_task,
        kwargs={
            'session_id': st.session_state['session_id'],
            'client': client,
            'workflow': workflow
        })
    st.session_state['state']['openai_request_task_data'] = st.session_state['openai_request_manager'].get_result(st.session_state['session_id'])