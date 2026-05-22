"""CLI: python -m src.cli ingest jsonplaceholder --pages 5"""
import asyncio
import typer

from .ingestion import ingest, get_watermark, init_db

app = typer.Typer()

SOURCES = {
    "fake_local": "http://127.0.0.1:8000/items",
    "jsonplaceholder": "https://jsonplaceholder.typicode.com/posts",  # sem watermark, mas serve
}


@app.command()
def ingest_cmd(source: str, pages: int = typer.Option(10, "--pages")):
    url = SOURCES.get(source)
    if not url:
        typer.echo(f"Fonte desconhecida: {source}. Disponíveis: {list(SOURCES)}")
        raise typer.Exit(1)
    n = asyncio.run(ingest(source, url, max_pages=pages))
    typer.echo(f"OK: {n} linhas ingeridas de {source}")


@app.command("watermark-show")
def watermark_show(source: str):
    asyncio.run(init_db())
    w = asyncio.run(get_watermark(source))
    typer.echo(f"{source} -> {w}")


if __name__ == "__main__":
    app()
