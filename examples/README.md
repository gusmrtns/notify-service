# Exemplos de Reuso (`examples/`)

Esta pasta demonstra o reuso do **`notify-service`** por múltiplos sistemas consumidores **completamente independentes**, sem copiar nenhum código do serviço — apenas consumindo a API REST com *tenants* e templates distintos.

## Pré-requisitos

1. Em um terminal, popule os tenants e suba o serviço:
   ```bash
   ./.venv/Scripts/python scripts/seed_tenants.py
   ./.venv/Scripts/uvicorn notify.main:app --reload
   ```

2. Em outro terminal, execute os consumidores:

### 1. E-commerce (`ecommerce_demo`)
Envia confirmação de pedido por e-mail (com fallback para push) e evento via webhook local:
```bash
./.venv/Scripts/python examples/ecommerce_demo/app.py
```

### 2. Sistema Acadêmico (`school_demo`)
Envia aviso de nota lançada por SMS (com fallback para push):
```bash
./.venv/Scripts/python examples/school_demo/app.py
```

### 3. Script CLI (`cli_demo`)
Dispara um alerta usando apenas `curl`:
```bash
bash examples/cli_demo/send_alert.sh
```

## Demonstração de resiliência ao vivo (`chaos.py`)

Derrube o canal `sms` (100% de falha) e rode o `school_demo` novamente para observar o fallback automático e a abertura do Circuit Breaker:

```bash
./.venv/Scripts/python scripts/chaos.py --channel sms --rate 1.0
./.venv/Scripts/python examples/school_demo/app.py
./.venv/Scripts/python scripts/chaos.py --channel sms --rate 0.0
```
