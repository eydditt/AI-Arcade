"""CrewAI real-agent adapter: preserve Crew/Task orchestration, meter provider calls."""
import json
from crewai import BaseLLM
from shared.model_adapter import get_model
from shared.meter import call
class TrackedCrewLLM(BaseLLM):
    arcade_role:str='agent'
    def call(self,messages,tools=None,callbacks=None,available_functions=None,from_task=None,from_agent=None,response_model=None,**kwargs):
        model=get_model()
        if isinstance(messages,str):messages=[{'role':'user','content':messages}]
        clean=[{'role':m.get('role','user'),'content':m.get('content','')} for m in messages]
        params={'model':model.qualified_model(),'messages':clean,'max_tokens':1024}
        if model.api_key:params['api_key']=model.api_key
        if model.base_url:params['api_base']=model.base_url
        response=call('kitchen',self.arcade_role,**params);text=response.choices[0].message.content
        if not isinstance(text,str) or not text.strip():raise ValueError('Empty model response')
        if response_model is not None:
            try:return response_model.model_validate_json(text)
            except ValueError:pass
        return text
    async def acall(self,*args,**kwargs):
        import asyncio
        return await asyncio.to_thread(self.call,*args,**kwargs)
    def supports_function_calling(self):return False
    def supports_stop_words(self):return False
    def get_context_window_size(self):return 8192
