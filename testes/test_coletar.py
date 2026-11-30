from coletor.coletar import coletar_insistindo

MUNDO = {"nome": "Collabra"}


class Relogio:
    """Relógio falso: `dormir` só avança o tempo, sem esperar de verdade."""

    def __init__(self):
        self.agora = 0.0
        self.esperas = []

    def relogio(self):
        return self.agora

    def dormir(self, segundos):
        self.esperas.append(segundos)
        self.agora += segundos


def test_tenta_de_novo_so_o_que_falhou_ate_dar_certo():
    chamadas = []

    def executar(plano):
        chamadas.append([c for _, _, cs in plano for c in cs])
        # Manutenção: ranking e guild falham nas duas primeiras tentativas; kills dá certo logo.
        if len(chamadas) <= 2:
            return [(MUNDO, None, [c for c in plano[0][2] if c != "kills"])]
        return []

    r = Relogio()
    falhou = coletar_insistindo(executar, [(MUNDO, None, ["ranking", "kills", "guild"])],
                                minutos=180, intervalo=10, dormir=r.dormir, relogio=r.relogio)
    assert falhou == []
    assert chamadas == [["ranking", "kills", "guild"], ["ranking", "guild"], ["ranking", "guild"]]
    assert r.esperas == [600, 600]


def test_desiste_quando_acaba_o_tempo():
    r = Relogio()
    falhou = coletar_insistindo(lambda plano: plano, [(MUNDO, None, ["ranking"])],
                                minutos=30, intervalo=10, dormir=r.dormir, relogio=r.relogio)
    assert falhou == [(MUNDO, None, ["ranking"])]
    assert len(r.esperas) == 3  # tentativas em 0, 10, 20 e 30 min; não espera além do limite


def test_sem_falha_nao_espera():
    r = Relogio()
    assert coletar_insistindo(lambda plano: [], [(MUNDO, None, ["ranking"])],
                              minutos=180, intervalo=10, dormir=r.dormir, relogio=r.relogio) == []
    assert r.esperas == []
