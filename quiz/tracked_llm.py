"""ADK custom LiteLLM client captures raw provider usage for each independent agent."""
from google.adk.models.lite_llm import LiteLLMClient,LiteLlm
from shared.meter import acall,call
class MeteredClient(LiteLLMClient):
    def __init__(self,step):self.step=step
    async def acompletion(self,model,messages,tools=None,**kwargs):
        return await acall('quiz',self.step,model=model,messages=messages,tools=tools,**kwargs)
    def completion(self,model,messages,tools=None,stream=False,**kwargs):
        if stream:raise RuntimeError('Quiz model streaming is not enabled')
        return call('quiz',self.step,model=model,messages=messages,tools=tools,**kwargs)

def tracked_model(step,opts):
    return LiteLlm(**opts,llm_client=MeteredClient(step))
