# Collabra XP (repositório tiagowitt/dashboard-tibia) — projeto novo (substitui o tibia-dados-dashboard)

Projeto pessoal do Tiago: coletar diariamente dados do Tibia (mundos **Collabra** e, desde 09/11/2026, **Descubra**) pela TibiaData API e analisá-los em um dashboard interativo. Este repositório é um recomeço do zero. O repositório antigo `tiagowitt/tibia-dados-dashboard` será apagado ao final.

## Requisitos

- **Custo zero.** Nada de hospedagem paga.
- **Nenhum segredo guardado.** Sem chaves de API, tokens ou JSON de service account em código, histórico ou Secrets. Se for preciso um segredo, pare e discuta alternativas antes.
  - **Exceção aceita pelo Tiago em 28/10/2026:** um token *fine-grained* do GitHub (só o repositório `dashboard-tibia`, só permissão Actions: read/write, validade de 1 ano) guardado **apenas no cron-job.org**, para disparar `diario.yml` às 06:30 exatas via `POST /repos/tiagowitt/dashboard-tibia/actions/workflows/diario.yml/dispatches`. O token nunca vai para o repositório nem para o chat. Alternativas avaliadas: Worker da Cloudflare tirando a "foto" dos dados às 06:30 sem token (recomendada, não escolhida) e só o `schedule` do GitHub (horário instável). **Renovar o token antes de vencer** (o Tiago anota a data).
- Ambiente do Tiago: Windows 10/11, VS Code, Python 3.13. Ele prefere receber scripts completos (não trechos) e ver opções com prós e contras antes de decisões de implementação.
- Textos, comentários e interface em português do Brasil.

## Arquitetura decidida

1. **Coleta:** GitHub Actions em Python, 1x por dia às **06:30 de Brasília = 09:30 UTC** (cron do GitHub em UTC: `30 9 * * *`; o Brasil não tem horário de verão, então não muda ao longo do ano). O GitHub pode atrasar execuções agendadas em alguns minutos. Grava com o `GITHUB_TOKEN` automático do workflow (`permissions: contents: write`), sem nenhum Secret.
2. **Armazenamento:** arquivos Parquet no próprio repositório, **consolidados por mês** (ex.: `dados/ranking/2026-10.parquet`), com deduplicação por chave na escrita. Nada de um arquivo por dia.
3. **Cálculo:** o mesmo workflow gera agregados prontos para o dashboard (XP diária, 7 e 30 dias, etc.), para o navegador não processar tudo.
4. **Dashboard:** site estático (HTML/JS, DuckDB-WASM se precisar de SQL no navegador) publicado na **Cloudflare Pages** (`https://dashboard-tibia.pages.dev`, fluxo Pages "legacy", output `site`, sem build, `SKIP_DEPENDENCY_INSTALL=1`), ligado ao repositório pela integração oficial. **Sem restrição de acesso** (decidido em 27/10/2026): o Cloudflare Access pedia cartão mesmo no plano grátis e o Tiago não quis. O site é público mas fora dos buscadores (`robots.txt`, `_headers` com `X-Robots-Tag: noindex`, meta robots).
5. **Sem BigQuery, sem Google Sheets, sem Apps Script.**

Repositório público (Actions ilimitado; os dados já são públicos no Tibia e no próprio repositório, por isso uma senha no site protegeria pouco). Alternativa avaliada e não adotada: Basic Auth via Pages Function com senha em variável da Cloudflare.

## Vários mundos (desde 09/11/2026)

- `config.toml` tem `[[mundos]]`: cada mundo com `nome`, `guilds` e `pt_padrao`. Collabra = Digit One + Digit One Academy (PT padrão de 5); **Descubra = Radioactive** (sem PT padrão). O primeiro da lista é o padrão do site.
- Dados por mundo: `dados/<mundo>/{ranking,kills,guild}/AAAA-MM.parquet` e `site/dados/<mundo>/` (resumo, historico, guild, kills). `dados/bosses.json` é compartilhado. `site/dados/mundos.json` lista os mundos (`nome`, `guilds`, `data_ref`) e tem o `gerado_em` que a conferência de publicação usa (gravado por último).
- A coleta das 06:30 coleta todos os mundos; `--so-faltantes` vale por mundo; `--mundo X` coleta só um. Os dados do Collabra foram movidos com `git mv` (histórico preservado).
- **Histórico do Descubra começa em 09/11/2026** (coleta manual às ~09h de Brasília; dia de referência 08/11). A TibiaData só dá o dia atual e o repositório antigo só tinha Descubra até jan/2026. O 1º dia tem XP 0 para todos; 7 e 30 dias se completam com o tempo (o site mostra um aviso enquanto o mundo tiver menos de 30 dias).
- Site: seletor de mundo no topo (`#sel-mundo`, lembrado em `localStorage` "mundo"); título da aba = "<mundo> XP", marca "Tibia XP". Preferências gravadas com prefixo do mundo (`Descubra:pt.lista`); no mundo padrão, sem a chave com prefixo, lê a antiga sem prefixo (preferências de antes do seletor). Tela Guild esconde o seletor de guild quando o mundo tem uma só.

## Troca de nick (desde 16/11/2026)

- `coletor/renomeacoes.py`: cada nome que aparece **pela primeira vez** no top é pesquisado em `GET /v5/character/{nome}`; se o personagem (do mesmo mundo) tem `former_names` que existem no nosso histórico, registra `data, antigo, novo` em `dados/<mundo>/renomeacoes.csv`. Pesquisar um nome antigo na API devolve o personagem com o nome atual. **Sem chute por level/XP**: testado em 16/11, a regra só pelos dados acertou 38 de 72 casos (erra muito perto do corte do top, level ~450).
- Roda na coleta diária logo depois do ranking de cada mundo (`detectar_do_dia`; falha só gera aviso). Checagem do histórico inteiro (uso único, ~15 min): `python -m coletor.renomeacoes`.
- Agregados juntam o histórico: `aplicar_renomeacoes` troca nomes antigos pelo atual (cadeias A→B→C resolvidas em `mapa_final`) no ranking e na guild, antes dos cálculos — XP do dia da troca é a real, não 0. `site/dados/<mundo>/renomeacoes.json` (antigo → atual) faz a Análise PT trocar o nome sozinha (meta mantida) e a tela Jogador abrir o personagem atual.
- Caso que originou: Xar Lovinhu → **Raz Comportado** (04/11/2026, confirmado por `former_names`).
- Tela Guild & Kills tem a seção **"Trocas de nick"** (pedido de 16/11/2026: seção, não aba): `site/dados/<mundo>/trocas.json` (`gerar_trocas`): **uma linha por troca real**, montada pela linha do tempo dia a dia de todos os nomes do personagem (cada mudança de nome entre aparições seguidas é uma troca — cobre várias trocas e idas e voltas, ex. Goght Vallen → Jealusz em jul e Jealusz → Sabio Sorcerer Vacariano em nov). Colunas: data (primeiro dia com o nome novo), nome antigo, nome novo daquela troca ("hoje X" se mudou depois), voc, level e guild atual; filtro "Das guilds" (segue o seletor de guild da tela) ou "Todo o top 1000", busca, e rolagem como a tabela de Membros (sem "Mostrar mais").

## Decisões de implementação (27/10/2026)

- **Python 3.13** em `.venv` (criado com `py -3.13 -m venv .venv`; o `python` do PATH do Tiago é 3.11). Rodar módulos com `.venv\Scripts\python -m coletor.coletar`.
- **pandas + pyarrow** para processamento; **config em TOML** (`config.toml`, lido com `tomllib`); **agregados em JSON pronto por tela** em `site/dados/` (sem DuckDB-WASM).
- Parquet mensal em `dados/<mundo>/{ranking,kills,guild}/AAAA-MM.parquet`, particionado pelo mês de `extraction_date` (tipo date32), compressão zstd. Na regravação, chave repetida → a linha nova substitui a antiga.
- Colunas mantêm os nomes de origem para facilitar a migração: ranking `extraction_date, rank, name, vocation, level, value`; kills `extraction_date, race, last_day_killed, last_day_players_killed, last_week_killed, last_week_players_killed`; guild `extraction_date, guild_name, rank, character_name, vocation, level, joined_date, status`. `world` e `type` do formato antigo foram descartados.
- Data de extração = data em Brasília (UTC−3 fixo, sem depender de tzdata).
- **Migração de ranking e kills feita em 27/10/2026** (`python -m migracao.migrar_antigo`): 312 dias de 15/12/2025 a 27/10/2026, 312.000 linhas de ranking e 417.578 de kills, além do `bosses.json`. Faltam 23 a 27/12/2025 nos dois conjuntos (a regra dos 10 dias cobre). Em 11/05 e 14/05 alguns ranks se repetem porque as duplicatas vinham de dois estados do highscore; em 10/01 há um empate real de XP. Burtantan 26/10 conferido (dia, 7 e 30 dias batem).
- **Histórico de guild começa em 27/10/2026** (decisão do Tiago: o histórico antigo é irrelevante e não será migrado). O primeiro dia veio de uma coleta manual às ~13h de Brasília; a partir daí é o workflow diário. Telas como "entradas e saídas em 30 dias" só ficam completas depois de 30 dias de coleta.
- **Agregados** (`python -m coletor.agregados`, ~5 s para os dois mundos) → `site/dados/<mundo>/`: `resumo.json` (datas, meses, faixas, PT padrão, `guild_de` nome→guild, `medias_faixa` por guild e "Todas"), `historico/AAAA-MM.json` (por mês do dia de referência; colunas `data, rank, nome, voc, level, xp, xp_dia, xp_7, xp_30, lv_30, var_rank`; ~2 MB, ~800 KB gzip por mês), `guild.json` (membros atuais, membros por dia, composição faixa × vocação, entradas e saídas 30 dias) e `kills.json` (**todas** as criaturas com ≥1 morte e todos os matadores em 1/7/30 dias — desde 17/11/2026; antes era top 50/30 e o site mostrava 20; listas com rolagem vertical, bosses por período, histórico diário só de Nemesis) e `atual.json` (situação de cada nome na data de referência; ver Lógica de negócio). Tabelas em JSON vão como `{"colunas": [...], "linhas": [[...]]}`. Vocações viram siglas EK/RP/ED/MS/EM (promovida ou não). Contas de meta ficam no navegador.
- **Comparação da PT (decidido em 27/10/2026):** usa a média da faixa **da guild do próprio jogador** (`medias_faixa[guild_de[nome]][faixa]`), não a das duas guilds juntas. Jogador sem guild, ou faixa sem média, mostra "—".
- **Regra de sessão implementada:** nova sessão quando os dias **ausentes** entre duas aparições (diferença de datas − 1) passam de `dias_troca_de_dono` (10). Volta após 10 dias ausente = mesma sessão; após 11 = nova. Validado: Burtantan 26/10 e XP 30 dias igual à conta direta para os 921 jogadores presentes nos 30 dias.
- **Workflows** (`.github/workflows/`): `diario.yml` (09:30 UTC + reserva 11:47 UTC, ambos com `--so-faltantes`, que pula conjuntos já coletados no dia; o botão "Run workflow" tem a opção `forcar` para recoletar. Motivo: em 28/10/2026 o agendamento das 09:30 não disparou — o GitHub não garante horário de `schedule`. O disparo principal passou a ser o cron-job.org às 06:30 (workflow_dispatch); os dois `schedule` ficam como reserva e viram no-op se o dia já estiver completo. Fluxo: coleta → agregados → commit de `dados/` e `site/dados/`; a falha de um conjunto não impede salvar os outros, e o job fica vermelho no fim), `semanal.yml` (segunda 10:00 UTC: bosses → agregados → commit) e `testes.yml` (pytest em push de código). Os dois primeiros compartilham `concurrency: dados`. Actions fixadas por SHA: checkout v7.0.1, setup-python v7.0.0. **Os JSON de `site/dados/` são versionados** (decisão de 27/10/2026); a Cloudflare só publica `site/`, sem build.
- **Dashboard** (`site/`, JS puro com módulos ES, sem build): `index.html`, `css/estilo.css` (tokens de cor claro/escuro; vocações com cores fixas EK azul, RP laranja, ED verde-água, MS amarelo, EM rosa — paleta validada para daltonismo), `js/app.js` (rotas por `#hash`: `#ranking`, `#jogador/Nome`, `#pt`, `#guild`), `js/dados.js`, `js/util.js` (fórmula de XP, metas), `js/graficos.js` e `js/telas/*.js`. Chart.js 4.5.1 copiado em `site/vendor/` (sem CDN); fonte Inter variável em `site/fontes/` (licença OFL). Estilo "refinado e limpo" (escolhido em 27/10/2026): cabeçalho fixo com desfoque, título por tela, cartões com sombra suave, medalhas no top 3, vocações em etiquetas, linhas com degradê. Formato dos números (pedido do Tiago em 28/10/2026): **tabelas com valores inteiros e centralizados** (65.141.754, como na planilha); cards de indicadores, eixos e dicas dos gráficos usam o padrão do Tibia k / kk / kkk (65,1kk). Nomes ficam alinhados à esquerda. Preferências (tema, PT, metas) ficam no `localStorage` de cada navegador. Para testar local: `.venv\Scripts\python -m http.server 8080 --directory site` (config em `.claude/launch.json`).
- **Não rodar a coleta manualmente em 27/10/2026**: o dia 27/10 veio da coleta antiga das 06:01, e uma coleta à tarde o sobrescreveria com dados de outro horário (quebra o Burtantan 26/10). A primeira execução agendada é 28/10.
- **Publicação:** em 06/11/2026 a coleta rodou e commitou normalmente, mas a Cloudflare falhou na etapa "Deploying" do commit `d8d87d8` (o de 05/11, igual, publicou). Um novo commit republicou. **Desde então o `diario.yml` confere sozinho** (etapa "Conferir se o site publicou", `python -m coletor.publicacao`): compara o `gerado_em` do `site/dados/mundos.json` local com o do site no ar por até `[site] espera_minutos` (6); se não bater, grava `site/dados/reenvio.txt`, commita para a Cloudflare tentar de novo (até 2 reenvios) e, se ainda falhar, deixa o job vermelho. Só lê o site público, sem token.
- **Manutenção do Tibia (desde 30/11/2026):** a coleta diária roda com `--insistir`: o que falhar (ex.: highscore e guild com o Tibia em manutenção às 06:30) é tentado de novo a cada `[coleta] intervalo_insistencia_minutos` (10) por até `insistir_minutos` (180), só nos conjuntos que falharam (`coletar_insistindo` em `coletor/coletar.py`). Job com `timeout-minutes: 210`. Motivo: em 30/11 a manutenção derrubou ranking e guild às 06:30 e o complemento foi manual às 08:50.
- **Atenção:** o highscore da TibiaData muda ao longo do dia (não é só 1x/dia). A coleta antiga rodava sempre às ~09:01 UTC. Manter o horário fixo para os números serem comparáveis. 09:30 UTC fica depois do server save tanto no horário de verão europeu (08:00 UTC) quanto no de inverno (09:00 UTC).

## Coleta (TibiaData API v5)

Migrado da v4 (4.10.0) para a **v5 (5.1.0) em 04/11/2026**: mesmos campos nos três endpoints; só mudou `BASE_TIBIADATA` em `coletor/api.py`. A API pública está em *restriction mode*: highscore por vocação (`knights`, `paladins`…) responde erro 9002 em v4 e v5 — só `all` funciona. Alternativa avaliada para top 1000 por vocação: rodar a TibiaData própria (Docker) no Actions, ainda não testada.

Sempre usar sessão com retry/backoff (429/5xx), timeout e `User-Agent` próprio.

| Dado | Endpoint | Observações |
|---|---|---|
| Highscore de XP | `https://api.tibiadata.com/v5/highscores/Collabra/experience/all/{page}` | Páginas 1 a 20 (50 por página = top 1000). Campos: rank, name, vocation, world, level, value |
| Kill statistics | `https://api.tibiadata.com/v5/killstatistics/Collabra` | race, last_day_killed, last_day_players_killed, last_week_killed, last_week_players_killed |
| Guilds | `https://api.tibiadata.com/v5/guild/{nome}` | "Digit One" e "Digit One Academy". Campos: name, rank, vocation, level, joined, status |
| Bosses (semanal) | `https://tibia.fandom.com/api.php` (categorymembers) | Categorias Bane_Bosses, Archfoe_Bosses, Nemesis_Bosses → `dados/bosses.json` |

Mundos e guilds ficam em `config.toml` (`[[mundos]]`), nunca fixos no código. Os endpoints acima valem para qualquer mundo (troque `Collabra` pelo nome).

## Lógica de negócio (validada contra a planilha antiga — os números bateram)

- **Dia de referência = data da extração − 1 dia.** O highscore extraído hoje reflete a XP de ontem; o kill statistics `last_day_*` também.
- **XP ganha no dia** = XP total do dia − XP total da aparição anterior do mesmo nome.
- **Troca de dono:** se o nome ficar mais de 10 dias sem aparecer no top 1000, começa uma nova "sessão" e a XP da primeira aparição é 0 (evita somar o histórico de outra pessoa). Dias ausentes até 10 acumulam no dia de retorno.
- **XP 7 / 30 dias** = soma da XP ganha nos últimos 7 / 30 dias de calendário, dentro da mesma sessão.
- **Números sempre na data de referência (corrigido em 16/11/2026):** quem não aparece no último dia (saiu do top, trocou de nome) **não** carrega os números do último dia em que apareceu: XP do dia = 0, XP 7/30 dias e levels em 30 dias somam só o que caiu dentro das janelas que terminam na data de referência; level e XP total são os últimos conhecidos; sem rank. Calculado em `situacao_atual` (`coletor/agregados.py`) → `site/dados/<mundo>/atual.json` (todos os nomes vistos nos últimos 30 dias); as telas PT e Jogador usam esse arquivo para os indicadores (o histórico continua vindo de `historico/`). Caso que revelou o erro: Xar Lovinhu, fora do top desde 02/11. Gráficos do Jogador usam **eixo de calendário até a data de referência**: dia sem registro = **XP 0** (sem sombreado — pedido do Tiago em 16/11/2026), a média móvel de 7 dias soma esses zeros (`mediaMovel7` em `site/js/telas/jogador.js`, sem misturar sessões), o level repete o último conhecido e a posição fica vazia; o histórico diário mostra uma linha por período sem registro. **Sem quadros de aviso de "fora do top"** (pedido do Tiago em 16/11/2026).
- **Variação de rank** = rank anterior − rank atual (positivo = subiu).
- **Fórmula de XP por level (Tibia):** XP(L) = 50/3·L³ − 100·L² + 850/3·L − 200.
- **Meta de level:** XP que falta = XP(meta) − XP atual; dias no ritmo atual = falta ÷ (XP 30 dias ÷ 30); XP/dia necessária até 31/12 = falta ÷ dias até 31/12, **arredondado para cima**, com os dias contados a partir da **data da atualização** (dia de referência + 1): dados de 27/10, atualizados em 28/10 → 64 dias (conferido com a planilha em 28/10/2026).
- **Média da guild por faixa de level:** faixas "2 - 199", "200 - 299" … "1900 - 1999", "2000+". Média da XP 30 dias apenas dos membros da guild que estão no top 1000 no último dia. Comparação de um jogador = XP 30 dias dele ÷ média da faixa dele − 1.

## Dashboard (telas)

1. **Ranking XP:** top por XP no dia / 7 dias / 30 dias, com seletor de data, busca, filtro por vocação e por guild, variação no highscore.
2. **Jogador:** KPIs (level, levels em 30 dias, XP dia/7/30, média diária, rank), gráficos de XP por dia (barras + média móvel 7d), level e posição no highscore, calculadora de meta, histórico diário.
3. **Análise PT:** escolher até 7 personagens (padrão: Burtantan 800, Xar Lovinhu 800, Kelvin Klein 900, Parametro Arda 900, Neevez Relajado 1000 — nome e meta), tabela comparativa com **personagens nas colunas e indicadores nas linhas** (como a planilha: Level atual, Levels em 30 dias, Média de XP diária, XP ontem, XP 7 dias, XP 30 dias, % vs média da guild na faixa, Meta, Dias para a meta; a **meta é editada direto na linha Meta do Comparativo** — o editor de personagens só tem os nomes), tabela "Levels possíveis até 31/12" (linhas de 50 em 50 levels; cada célula = já atingido / atinge / não atinge no ritmo dos últimos 30 dias, com a XP/dia necessária; linha final com o level previsto em 31/12; sem metas nem estrela — a meta fica no Comparativo), gráfico de XP dos últimos 30 dias. O prazo vem do ano da data de referência e, a partir do próprio 31/12, passa para o ano seguinte (`prazoAnual` em `site/js/util.js`).
4. **Guild & Kills:** membros por dia, composição por faixa × vocação, média de XP por faixa nas duas guilds, entradas e saídas em 30 dias; criaturas mais mortas, quem mais matou jogadores, bosses mortos (Nemesis/Archfoe/Bane).

Cores por vocação fixas (EK, RP, ED, MS, EM). Tema claro e escuro. Funcionar no celular.

## Migração dos dados antigos

Origem: repositório antigo (público), clonar com `git clone --depth 1 https://github.com/tiagowitt/tibia-dados-dashboard`.

- `dados/ranking/Collabra/*.parquet` → highscore desde 15/12/2025 (arquivos `highscores_*` até 23/01/2026 e `ranking_*` depois; mesmo esquema). **Atenção:** há 81 linhas duplicadas (mesmo nome e data) em 11/05 e 14/05/2026 — manter a de maior XP.
- `dados/kill_statistics/Collabra/*.parquet` → kills desde 15/12/2025 (`killstatistics_*` e `kill_statistics_*`).
- `dados/bosses.json`.
- **Descartar** as pastas dos outros 86 mundos (só têm dez/2025–jan/2026 e ninguém usa).
- **Histórico de guild:** não será migrado (decidido em 27/10/2026). O histórico começa com a coleta nova. O BigQuery não é usado para nada no projeto novo.

## Segurança — situação atual e limpeza

- No repositório antigo, um token do Apps Script ficou escrito no workflow de 19/05 a 16/09/2026 e continua visível no histórico. A chave JSON do Google (`GCP_SA_KEY`) nunca foi publicada.
- Até 27/10/2026, a planilha **principal** (Apps Script com URL `.../AKfycbz9Br7f.../exec`) ainda aceitava o token antigo. O Tiago não usa mais essa planilha. **Prioridade:** arquivar a implantação dela (Apps Script > Implantar > Gerenciar implantações > Arquivar) e apagar a planilha.
- A planilha "Controle PT 22h" fica sem Apps Script no novo fluxo: arquivar a implantação dela também.
- **27/10/2026:** o Tiago arquivou as implantações do Apps Script das duas planilhas. Ainda falta apagar a planilha principal (opcional, ela não é mais usada).

- **16/11/2026:** o repositório antigo ainda rodava todo dia (coleta + envio ao BigQuery, ou seja, a `GCP_SA_KEY` dele segue válida) e o "bosses semanal" falhava todo sábado — eram esses os e-mails de falha do GitHub. **Todos os workflows dele foram removidos** (commit `b61d0dd` no repositório antigo, apagando `.github/workflows/`). No mesmo dia o disparo das 06:30 do cron-job.org não chegou ao GitHub; a coleta foi rodada manualmente às 07:20 de Brasília (commit "Coleta 2026-11-16 (manual…)").

Limpeza final, depois que o projeto novo rodar com sucesso por alguns dias:
1. Apagar o repositório `tiagowitt/tibia-dados-dashboard`.
2. No Google Cloud (projeto `tibia-analytics`): apagar a chave JSON da service account, ou o projeto inteiro.
3. Apagar arquivos `.json` de chave no computador.

## Ordem de trabalho sugerida

1. Arquivar as implantações do Apps Script (segurança, imediato). (feito em 27/10/2026, nas duas planilhas)
2. Montar o repositório: configuração, coletor, agregados, testes locais. (feito em 27/10/2026)
3. Migrar os dados antigos para o formato mensal e validar contagens (ex.: Burtantan em 26/10/2026 = XP no dia 94.671.271; 7 dias 538.266.556; 30 dias 1.972.989.406). (feito em 27/10/2026)
4. Workflows (diário e semanal) com `permissions` mínimas e actions em versões atuais. (feito em 27/10/2026; primeira execução agendada 28/10)
5. Dashboard. (feito em 27/10/2026)
6. Cloudflare Pages (feito em 27/10/2026; Access descartado).
7. Ligar Secret scanning e Push protection no repositório novo. (feito em 27/10/2026: já vinham ligados; Dependabot alerts ligado pelo Tiago, security updates desligado)
8. Limpeza final.
