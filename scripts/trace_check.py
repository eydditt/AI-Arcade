"""Send one harmless fake generation, with no paid model calls."""
import os, sys, uuid
from pathlib import Path
sys.path.insert(0,str(Path(__file__).absolute().parents[1]))
os.environ['OTEL_SDK_DISABLED']='false'
os.environ['LLM_PROVIDER']='fake'
os.environ['LLM_MODEL']='fake'
from shared.tracing import client,observation
from shared.model_adapter import get_model
c=client()
if c is None or not c.auth_check():raise SystemExit('Langfuse disabled or authentication failed')
with observation('system','trace_check',game_id=uuid.uuid4().hex) as span:
    if span is None:raise SystemExit('Cannot create trace')
    get_model().generate('system','fake_generation','Synthetic test','Synthetic test',fake_output='OK')
    print('Trace ID:',span.trace_id)
c.flush()
print('Trace sent; verify it appears in your AI-Arcade Langfuse project.')
