# Situação do Projeto

| Item | Situação |
| --- | --- |
| Conjunto bruto da indústria siderúrgica | disponível localmente |
| Notebook de EDA | concluído |
| Notebook de preparação | 02 (síntese exploratória e protocolo publicado); aprovação formal pendente |
| Módulo de pré-processamento | `preprocessing.py` com testes |
| Notebook de modelagem | seleção do modelo base e avaliação histórica registradas; filtro de transição avaliado depois |
| Modelo selecionado | K-Means, três regimes, apenas variáveis elétricas |
| Detector de anomalias | Isolation Forest, limiar no percentil 99 dos escores da validação |
| Filtro de transição | v1.1: alertas nas fronteiras de regime suprimidos (59 → 7 na validação) |
| Avaliação temporal | concluída em novembro–dezembro; a EDA prévia incluiu todo o ano |
| Pacote serializado | `final_model.joblib` com `ModelBundle.predict` e testes |
| Manifesto de integridade | `metadata/manifest.json` com SHA-256 por artefato e proveniência dos dados brutos; verificado por `uv run regime-analysis` |
| Classificação supervisionada | KNN no notebook 03; F1 macro de 0,919 na validação e 0,593 no teste histórico |
| Reprodução | `uv run invoke notebooks` executa 01–03 em ordem |
| Streamlit | resultados históricos e aplicação do modelo documentados em [Implementação](implementation.md) |
| MkDocs | documentação dos resultados dos notebooks e de seus limites |

## Pendências

A análise dos notebooks está publicada. As revisões abaixo continuam em aberto; veja
[Revisão da equipe](team-review.md) para as evidências e perguntas propostas.

1. **Revisão da equipe do projeto** das decisões metodológicas D1–D9;
2. **Revisão da equipe da planta** dos três nomes propostos para os regimes e da origem
   da energia reativa adiantada;
3. **Revisão pela operação** dos alertas mantidos e suprimidos, além de uma amostra de
   leituras sem alerta, antes de julgar o filtro de transição ou a qualidade da detecção;
4. detalhar as contribuições individuais, se necessário; as funções informadas estão no
   [histórico do projeto](project-history.md#equipe-e-responsabilidades).

## Resolvido

- **Convenção de horário.** O notebook 01 documenta a leitura que encerra o dia na
  fonte; o notebook 02 corrige seu timestamp antes da divisão cronológica.
