import typer

from gridpulse import __version__

app = typer.Typer(
    name="gridpulse",
    help="Lightweight Energy and Climate Analytics Data Engineering Platform.",
    no_args_is_help=True,
)


@app.callback()
def main() -> None:
    pass


@app.command()
def version() -> None:
    typer.echo(f"GridPulse v{__version__}")


if __name__ == "__main__":
    app()
