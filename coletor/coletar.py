"""Coleta diária: highscore de XP (top 1000), kill statistics e membros das guilds, de cada mundo.

Uso:
    python -m coletor.coletar                       # coleta todos os mundos e grava em dados/<mundo>/
    python -m coletor.coletar --mundo Descubra      # só um mundo (pode repetir)
    python -m coletor.coletar --somente ranking     # só um conjunto (pode repetir)
    python -m coletor.coletar --pasta-dados C:\\tmp  # grava em outra pasta (testes)
    python -m coletor.coletar --so-faltantes        # só o que ainda não tem o dia de hoje
    python -m coletor.coletar --insistir            # se algo falhar (ex.: Tibia em manutenção), tenta de novo por um tempo

Cada conjunto de cada mundo é coletado e gravado de forma independente: se um falhar, os
outros continuam sendo salvos, e o script termina com código 1 para o workflow acusar o erro.
"""

import argparse
import os
import sys
import time
from datetime import date
from pathlib import Path

import pandas as pd

from coletor.api import ClienteAPI, ErroAPI
from coletor.armazenamento import gravar_mensal, ler_conjunto
from coletor.config import PASTA_DADOS, carregar_config, hoje_brasilia
from coletor.renomeacoes import detectar_do_dia


def coletar_ranking(api: ClienteAPI, cfg: dict, mundo: dict, data_extracao: date) -> pd.DataFrame:
    total_paginas = cfg["coleta"]["paginas_highscore"]
    linhas = []
    for pagina in range(1, total_paginas + 1):
        hs = api.highscore_pagina(mundo["nome"], pagina)
        linhas.extend(hs["highscore_list"] or [])
        print(f"  highscore página {pagina}/{total_paginas}: {len(linhas)} linhas", flush=True)

    df = pd.DataFrame(linhas)
    esperado = total_paginas * 50
    if len(df) < esperado:
        raise ErroAPI(f"highscore incompleto: {len(df)} de {esperado} linhas")

    # Se o highscore mudar no meio da coleta, um nome pode aparecer em duas páginas.
    df = df.sort_values("rank").drop_duplicates("name", keep="first")
    df["extraction_date"] = data_extracao
    return df[["extraction_date", "rank", "name", "vocation", "level", "value"]]


def coletar_kills(api: ClienteAPI, cfg: dict, mundo: dict, data_extracao: date) -> pd.DataFrame:
    ks = api.kill_statistics(mundo["nome"])
    df = pd.DataFrame(ks["entries"])
    if df.empty:
        raise ErroAPI("kill statistics vazio")
    df["extraction_date"] = data_extracao
    print(f"  kill statistics: {len(df)} criaturas", flush=True)
    return df[["extraction_date", "race", "last_day_killed", "last_day_players_killed",
               "last_week_killed", "last_week_players_killed"]]


def coletar_guilds(api: ClienteAPI, cfg: dict, mundo: dict, data_extracao: date) -> pd.DataFrame:
    partes = []
    for nome in mundo["guilds"]:
        guild = api.guild(nome)
        if guild.get("world") and guild["world"] != mundo["nome"]:
            raise ErroAPI(f"guild '{nome}' é do mundo {guild['world']}, não de {mundo['nome']}")
        membros = pd.DataFrame(guild["members"] or [])
        if membros.empty:
            raise ErroAPI(f"guild '{nome}' sem membros (nome errado ou guild desfeita?)")
        membros = membros.rename(columns={"name": "character_name", "joined": "joined_date"})
        membros["guild_name"] = guild["name"]
        partes.append(membros)
        print(f"  guild {guild['name']}: {len(membros)} membros", flush=True)

    df = pd.concat(partes, ignore_index=True)
    df["extraction_date"] = data_extracao
    return df[["extraction_date", "guild_name", "rank", "character_name", "vocation",
               "level", "joined_date", "status"]]


COLETORES = {
    "ranking": coletar_ranking,
    "kills": coletar_kills,
    "guild": coletar_guilds,
}


def ja_coletados(pasta_mundo: Path, data_extracao: date) -> set[str]:
    """Conjuntos do mundo que já têm linhas com a data de extração informada."""
    return {c for c in COLETORES
            if not (df := ler_conjunto(c, pasta_mundo)).empty and (df["extraction_date"] == data_extracao).any()}


def avisar_workflow(**saidas) -> None:
    """Passa valores para os próximos passos do GitHub Actions (sem efeito fora dele)."""
    if destino := os.environ.get("GITHUB_OUTPUT"):
        with open(destino, "a", encoding="utf-8") as f:
            for chave, valor in saidas.items():
                f.write(f"{chave}={valor}\n")


def executar_plano(api: ClienteAPI, cfg: dict, plano: list, data_extracao: date) -> list:
    """Coleta cada conjunto do plano. Devolve o plano do que falhou (mesmo formato), para tentar de novo."""
    falhou = []
    for mundo, pasta, conjuntos in plano:
        ruins = []
        for conjunto in conjuntos:
            print(f"[{mundo['nome']} / {conjunto}]", flush=True)
            try:
                df = COLETORES[conjunto](api, cfg, mundo, data_extracao)
                for arquivo in gravar_mensal(df, conjunto, pasta):
                    print(f"  gravado: {arquivo}", flush=True)
                if conjunto == "ranking":
                    # Troca de nick: só complementa os dados, então uma falha aqui não derruba a coleta.
                    try:
                        detectar_do_dia(api, mundo["nome"], pasta, data_extracao)
                    except Exception as e:  # noqa: BLE001
                        print(f"  aviso: checagem de troca de nick falhou: {e}", file=sys.stderr, flush=True)
            except (ErroAPI, KeyError) as e:
                print(f"  ERRO: {e}", file=sys.stderr, flush=True)
                ruins.append(conjunto)
        if ruins:
            falhou.append((mundo, pasta, ruins))
    return falhou


def coletar_insistindo(executar, plano: list, minutos: float, intervalo: float,
                       dormir=time.sleep, relogio=time.monotonic) -> list:
    """Executa o plano e, enquanto sobrar falha e houver tempo, espera `intervalo` minutos e
    tenta de novo só o que falhou. Feito para manutenção do Tibia às 06:30: em vez de esperar a
    reserva do GitHub (que atrasa horas), a própria coleta pega os dados assim que o jogo volta."""
    limite = relogio() + minutos * 60
    falhou = executar(plano)
    while falhou and relogio() + intervalo * 60 <= limite:
        nomes = ", ".join(f"{m['nome']}/{c}" for m, _, cs in falhou for c in cs)
        print(f"Falharam: {nomes}. Tentando de novo em {intervalo:g} min "
              f"(até {max(0, (limite - relogio()) / 60):.0f} min restantes).", flush=True)
        dormir(intervalo * 60)
        falhou = executar(falhou)
    return falhou


def main() -> int:
    cfg = carregar_config()
    nomes_mundos = [m["nome"] for m in cfg["mundos"]]
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--mundo", choices=nomes_mundos, action="append",
                        help="coletar só este mundo (pode repetir)")
    parser.add_argument("--somente", choices=COLETORES, action="append",
                        help="coletar só este conjunto (pode repetir)")
    parser.add_argument("--so-faltantes", action="store_true",
                        help="pular o que já tem o dia de hoje (execuções de reserva)")
    parser.add_argument("--insistir", action="store_true",
                        help="se algo falhar, tentar de novo a cada [coleta] intervalo_insistencia_minutos "
                             "por até [coleta] insistir_minutos (config.toml)")
    parser.add_argument("--pasta-dados", type=Path, default=PASTA_DADOS)
    args = parser.parse_args()

    api = ClienteAPI(
        user_agent=cfg["coleta"]["user_agent"],
        timeout=cfg["coleta"]["timeout_segundos"],
        tentativas=cfg["coleta"]["tentativas"],
    )
    data_extracao = hoje_brasilia()
    mundos = [m for m in cfg["mundos"] if not args.mundo or m["nome"] in args.mundo]
    print(f"Coleta de {data_extracao} ({', '.join(m['nome'] for m in mundos)})", flush=True)

    # Plano: o que coletar em cada mundo (com --so-faltantes, pula o que já tem o dia de hoje).
    plano = []
    for mundo in mundos:
        pasta = args.pasta_dados / mundo["nome"]
        conjuntos = list(args.somente or COLETORES)
        if args.so_faltantes:
            prontos = ja_coletados(pasta, data_extracao)
            if prontos:
                print(f"{mundo['nome']}: já coletados hoje (pulando): {', '.join(sorted(prontos))}", flush=True)
            conjuntos = [c for c in conjuntos if c not in prontos]
        if conjuntos:
            plano.append((mundo, pasta, conjuntos))

    if not plano:
        print("Nada a coletar: o dia de hoje já está completo em todos os mundos.")
        avisar_workflow(coletou="false")
        return 0
    avisar_workflow(coletou="true")

    executar = lambda p: executar_plano(api, cfg, p, data_extracao)  # noqa: E731
    if args.insistir:
        falhou = coletar_insistindo(executar, plano, cfg["coleta"]["insistir_minutos"],
                                    cfg["coleta"]["intervalo_insistencia_minutos"])
    else:
        falhou = executar(plano)

    if falhou:
        nomes = ", ".join(f"{m['nome']}/{c}" for m, _, cs in falhou for c in cs)
        print(f"Falharam: {nomes}", file=sys.stderr)
        return 1
    print("Coleta concluída.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
