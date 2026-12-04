"""Optional ADK developer playground. Run only with a configured, approved real model."""
from google.adk.agents import Agent,ParallelAgent
from shared.model_adapter import get_model
from quiz.main import PERSONAS
from quiz.tracked_llm import tracked_model
m=get_model()
if m.provider=='fake':
    raise RuntimeError('ADK developer playground uses real provider calls; configure a model before opening it.')
opts={'model':m.qualified_model(),'api_key':m.api_key}
if m.base_url:opts['api_base']=m.base_url
root_agent=ParallelAgent(name='quiz_developer_panel',sub_agents=[Agent(name=n,model=tracked_model(n,opts),instruction=persona+' Answer the user-provided multiple-choice question independently as JSON with zero-based pick. Never request an answer key.') for n,persona in PERSONAS.items()])
