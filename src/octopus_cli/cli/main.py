import typer

app = typer.Typer(name="oc", help="Octopus CLI for swimming data.")

from octopus_cli.cli import ctsa, tps, kcsat, kmaf, tsa, tpds, tpes, tpesa, xports, zmax, ntcs, tycs, lion

app.add_typer(ctsa.app, name="ctsa", help="CTSA crawler commands")
app.add_typer(tps.app, name="tps", help="TP Sport crawler commands")
app.add_typer(kcsat.app_kcsat, name="kcsat", help="KCSAT Kaohsiung (Default)")
app.add_typer(kcsat.app_das, name="das", help="Dream Academy of Sports")
app.add_typer(kcsat.app_das, name="swim4", help="Alias: Dream Academy of Sports")
app.add_typer(kcsat.app_tcmss, name="tcmss", help="Taichung Middle School Sports")
app.add_typer(kcsat.app_tcmss, name="swim6", help="Alias: Taichung Middle School Sports")
app.add_typer(kcsat.app_khmss, name="khmss", help="Kaohsiung Middle School Sports")
app.add_typer(kcsat.app_khmss, name="swim7", help="Alias: Kaohsiung Middle School Sports")
app.add_typer(kcsat.app_tcsa, name="tcsa", help="Taichung Sports Association")
app.add_typer(kcsat.app_tcsa, name="swim8", help="Alias: Taichung Sports Association")
app.add_typer(kmaf.app, name="kmaf", help="KMAF crawler commands")
app.add_typer(tsa.app, name="tsa", help="TSA crawler commands")
app.add_typer(tpds.app, name="tpds", help="TP Division Sport (DSport) commands")
app.add_typer(tpes.app, name="tpes", help="TP Education Sport (ESport) commands")
app.add_typer(tpesa.app, name="tpesa", help="TPESA PDF crawler commands")
app.add_typer(lion.app, name="lion", help="Lion Cup (幼獅盃) PDF parser commands")
app.add_typer(xports.app, name="xports", help="XPORTS Google Sheet crawler commands")
app.add_typer(zmax.app, name="zmax", help="ZMAX crawler commands")
app.add_typer(ntcs.app, name="ntcs", help="New Taipei City Sports (NTCS) crawler commands")
app.add_typer(tycs.app, name="tycs", help="Taoyuan City Sports (TYCS) crawler commands")


@app.command()
def hello():
    print("Hello from Octopus CLI!")

@app.command()
def help(ctx: typer.Context):
    """Show help details."""
    ctx.parent.get_help()
    print(ctx.parent.get_help())


if __name__ == "__main__":
    app()
