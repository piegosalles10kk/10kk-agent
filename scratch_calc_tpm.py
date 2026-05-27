import sys
from datetime import datetime, timedelta
sys.path.append('/app')
from app.database import SessionLocal
from sqlalchemy import text

db = SessionLocal()
now = datetime.utcnow()

def get_tpm(minutes):
    t = now - timedelta(minutes=minutes)
    
    # Platform Chat
    res1 = db.execute(text("SELECT SUM(tokens_used) FROM platform_chat_messages WHERE created_at >= :t"), {'t': t}).scalar()
    chat_tokens = res1 or 0
    
    # Agent Metrics
    res3 = db.execute(text("SELECT SUM(tokens_used) FROM agent_metrics WHERE period_start >= :t"), {'t': t}).scalar()
    agent_tokens = res3 or 0
    
    total = chat_tokens + agent_tokens
    return total / minutes, total

tpm_1, tot_1 = get_tpm(1)
tpm_10, tot_10 = get_tpm(10)
tpm_60, tot_60 = get_tpm(60)

print(f'=== Consumo de Tokens ===')
print(f'Ultimo 1 minuto  : {tot_1} tokens (TPM: {tpm_1:.2f})')
print(f'Ultimos 10 min   : {tot_10} tokens (TPM: {tpm_10:.2f})')
print(f'Ultima hora (60m): {tot_60} tokens (TPM: {tpm_60:.2f})')
