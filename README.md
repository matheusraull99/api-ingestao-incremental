# API Ingestão Incremental

Ingestão **idempotente e incremental** de APIs REST paginadas — padrão para puxar diariamente dados de SaaS (Stripe, Salesforce, Bitrix24, GA, etc).

Resolve os 4 problemas clássicos:

1. **Paginação**: cursor-based e offset-based suportados via plugin
2. **Rate limit**: backoff respeitando `Retry-After` + token bucket local
3. **Watermark**: salva o `updated_at` máximo da última run; próxima run começa daí
4. **Idempotência**: dedup por `id` no destino — re-rodar 10x produz o mesmo estado final

## Stack

- httpx (async, conexão keep-alive)
- pydantic v2 (schema validation por endpoint)
- aiosqlite (estado de watermark + rate-limit)
- typer (CLI)

## Como rodar

```bash
pip install -r requirements.txt
# Subindo um fake API local pra demonstrar
python src/fake_api.py &        # roda em :8000
python -m src.cli ingest jsonplaceholder --pages 5
python -m src.cli watermark show jsonplaceholder
```

## Configuração de fonte (exemplo Bitrix24)

```python
# src/sources.py
SOURCES = {
    "bitrix_deals": Source(
        url="https://sua-empresa.bitrix24.com.br/rest/crm.deal.list",
        auth_header="Authorization",
        auth_value_env="BITRIX_TOKEN",
        pagination=CursorPagination(cursor_param="start", page_size=50),
        order_by="DATE_MODIFY",
        watermark_field="DATE_MODIFY",
        rate_limit=RateLimit(requests=2, per_second=1),
    ),
}
```

## Estado salvo (SQLite)

```sql
CREATE TABLE watermarks (
  source TEXT PRIMARY KEY,
  last_watermark TIMESTAMP,
  last_run_at TIMESTAMP,
  rows_ingested INTEGER
);

CREATE TABLE rate_limit (
  source TEXT, ts TIMESTAMP, requests INTEGER
);
```

Tudo em `state/ingestion.db` — versionável fora do git via `.gitignore`.

## Decisões técnicas

- **Async httpx**: a maior parte do tempo é wait — async dá 5-10x throughput vs requests síncrono em APIs com latência alta.
- **Watermark > timestamp local**: usa o `updated_at` do registro retornado, não `datetime.now()` — evita perder dados se o relógio do servidor estiver à frente.
- **Plugin de pagination**: o motor é o mesmo. Adicionar nova API = só registrar uma `Source` em `sources.py`.
- **CLI Typer**: comandos `ingest`, `watermark show`, `watermark reset`, `dry-run`.
