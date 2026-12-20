# Music Market Intelligence | Cozy Dream Nights

Data de corte 10/12/2026. O canal passa a ser planejado como catálogo musical internacional com ambientação premium. A música é hipótese de aquisição. A ambientação imersiva e noturna diferencia a experiência. O piloto prioritário de Nova York segue seu fluxo próprio de produção e aprovação.

Atualização posterior com dados do canal no [Master Strategic Plan](../MASTER-STRATEGIC-PLAN.md) e no [snapshot do Studio](studio-trends-2026-12-10.csv).

## Evidência coletada

Testamos 100 termos em 20 categorias. As consultas do índice de vídeos Brave foram executadas com oito consultas adicionais, incluindo sete buscas localizadas. As sete respostas HTTP 429 da primeira passagem retornaram HTTP 200 na segunda. A lista de descoberta é deduplicada por vídeo para a base principal. Mantivemos cartões com sinal temático no título, duração indexada a partir de 20 minutos e data utilizável. O nome público do canal é um identificador provisório, pois grafias iguais podem pertencer a canais diferentes. A descrição indexada é uma indicação audiovisual, sem auditoria integral das faixas ou dos quadros.

- [Base de vídeos](benchmarks-videos.csv) e [base de canais](benchmarks-channels.csv), com URLs diretas e referências de thumbnail.
- [Consultas e resultados brutos](discovery-hits.csv), [log inicial](discovery-log.csv) e [reexecução dos casos limitados](retry-log.csv).
- [Resumo por categoria](category-summary.csv), [amostras dos sete mercados](market-index-snapshot.csv), [visualizações indexadas pontuais](indexed-views.csv) e [fontes oficiais](sources.csv).

O índice encontrou **2.139 vídeos** de **1.129 nomes de canais**, com mediana de **138,8 minutos**. No recorte por data de publicação, 0 caem na janela de 30 dias, 420 na de 90 dias, 1.369 na de 12 meses e 1.932 na de cinco anos. **Correction (2026-12-19):** the zero refers only to the historical exact-date subset, not an index gap. A separate reassessment of the same raw snapshot found 246 unique eligible videos with day/week-based relative estimates in the 30-day window; 50 additional eligible videos have coarse month labels and are excluded from that estimate. See [corrected recency report](recency-correction-2026-12-10.csv) and `recency.py`. The original benchmark and editorial tables remain historical; do not use their recency counts alone to prioritize publication. Os recortes são cumulativos e medem oferta encontrada para as consultas, sem representar busca do público. Um vídeo pode contribuir para várias categorias. A tabela por mercado usa termos diferentes e mede os resultados dessas consultas, portanto não serve para ranquear os países.

O índice retornou pontualmente 13,6 mil para “CALM CHRISTMAS FIREPLACE MUSIC” e 2,47 mil para “Ambient Fireplace with Jazz & Classical Christmas Music Favorites”. São contagens arredondadas do cartão público, com data de atualização própria desconhecida. A maior parte do corpus chegou sem esse campo. Inscritos, frequência real, tamanho do canal e crescimento recente não puderam ser verificados. A primeira ocorrência observada na amostra pode orientar a investigação de canais emergentes, mas não data a criação do canal.

## Medidas e mercados

| Medida | Definição operacional | Situação |
|---|---|---|
| Volume de busca | Número absoluto de pesquisas em lugar e período | Indisponível |
| Interesse relativo | Série amostral 0–100, normalizada dentro da consulta e intervalo do Trends | Indisponível. Interface, endpoint de exploração e embed retornaram HTTP 429 no ambiente |
| Visualizações acumuladas | Contagem pública do vídeo em uma coleta datada | Apenas duas observações indexadas fora da coleta oficial |
| Velocidade de crescimento | Diferença entre duas contagens do mesmo vídeo dividida pelos dias entre coletas | Indisponível. Views divididas pela idade seriam uma média histórica, sem medir aceleração recente |
| Oferta indexada | Vídeos e nomes de canais recuperados nas consultas | Disponível, com viés de indexação |

O [plano Trends](trends-plan.csv) cobre global, EUA, Canadá, Reino Unido, Alemanha, França, Japão e Brasil nas quatro janelas, sempre com **YouTube Search**. Cada lote mantém `sleep music` como âncora e até quatro termos adicionais. Compare a razão para a âncora na mesma janela e mercado antes de cruzar lotes. Zero no Trends pode indicar amostra insuficiente. Valide sazonalidade pela recorrência em mais de um ano. Em 2026, trate o Natal como janela editorial, sem inferir pico a partir dos uploads. A YouTube Data API respondeu HTTP 403 sem credencial. O script `enrich-youtube.py` está pronto para uma chave autorizada e coleta snapshots de vídeos e canais em lotes de 50. Para medir crescimento, repita a coleta após 7 e 28 dias.

| Mercado | Consulta localizada e teste editorial |
|---|---|
| EUA | Christmas jazz e Manhattan. Usar o piloto de Nova York como primeiro teste. |
| Canadá | Smooth jazz; testar também piano e chalés de inverno. |
| Reino Unido | Late night jazz em inglês, com promessa explícita de relaxamento. |
| Alemanha | Consultar *Jazz zum Einschlafen* e *Klaviermusik zum Einschlafen*. |
| França | Consultar *jazz doux pour dormir* e *piano relaxant*. |
| Japão | Comparar *睡眠用 ジャズ* (sono) e *作業用BGM ジャズ* (foco). |
| Brasil | Bossa nova instrumental e piano para dormir. Testar Rio com metadados localizados. |
| Global | Comparar o mesmo painel de termos em inglês. A amostra pública não revela distribuição geográfica da audiência. |

## Dez oportunidades e cinco pilotos

A [matriz editorial](editorial.csv) inclui intenção, visual, destino, duração, título, referência e custo estimado em escala ordinal. As notas de diferenciação, potencial comercial e viabilidade autoral são julgamento editorial de 1 a 5. O custo é relativo à carteira, com 5 para mais esforço. A concorrência mostra nomes de canais recuperados por categoria e a demanda segue marcada como não medida. A ordem prioriza o calendário atual e a variedade dos cinco testes.

1. **Nova York · Christmas jazz.** 30 de 67 vídeos indexados da categoria foram publicados nos últimos 90 dias. Testar primeiro por encaixe no piloto existente.
2. **Chicago · late night jazz.** 127 vídeos na categoria, duração mediana de 125 min. Introduz uma intenção evergreen.
3. **Aspen · piano para dormir.** 121 vídeos de piano para dormir, mediana de 217 min. Testa a música como principal promessa.
4. **Chicago · piano natalino.** 42 de 93 vídeos indexados em 90 dias. Contrasta piano e jazz ainda na janela natalina.
5. **Rio · bossa nova instrumental.** 127 vídeos indexados para bossa nova, mediana de 119 min. Testa diferenciação musical e geográfica.
6. **Aspen · winter jazz.** 44 de 80 vídeos indexados em 90 dias. Permite testar inverno sem depender do Natal.
7. **Lago de Como · lounge jazz.** 128 vídeos, mediana de 173 min. Posicionamento de luxo para ouvir à noite.
8. **Lago de Como · jazz para dormir.** 83 vídeos, mediana de 127 min. Testa intenção de sono dentro do jazz.
9. **Manhattan · smooth jazz evergreen.** 139 vídeos, mediana de 183 min. Permite medir Nova York fora do Natal.
10. **Manhattan · jazz natalino de inspiração vintage.** 73 vídeos indexados, mediana de 90 min. Tratar a estética de época como direção para gravações originais.

As durações de 180 min representam o formato de lançamento proposto. Para cada piloto, primeiro aprovar a prévia de 30 s, o mix e a animação suave. Depois da publicação autorizada, medir em 7 e 28 dias as impressões e CTR por origem, duração média, horas assistidas por mil impressões e pesquisas no YouTube Studio quando disponíveis. Comparar sazonal e evergreen dentro do próprio grupo. Diante de poucas impressões, prolongar a observação antes de concluir. Manter lote inicial pequeno. As cinco propostas reservam dois lugares ao Natal e três a usos evergreen.

## Direitos, monetização e distribuição

**Priorizar composição e gravação originais.** A cada faixa registrar titularidade e percentuais da composição e do master, autores, intérpretes, autorização para sincronização, monetização, distribuição por território, prazo e exclusividade. Se houver encomenda, obter contrato e preservar stems, sessão e prova de entrega. Na música licenciada, verificar sincronização audiovisual, monetização, edição e repetição, uso em streaming, obrigação de atribuição, restrição territorial e autorização para Content ID separadamente. Uma composição antiga pode estar em domínio público enquanto um arranjo ou uma gravação recente continua protegido. A trilha natalina vintage deve começar por composições originais inspiradas na época ou por obras cuja situação foi verificada nos territórios relevantes, com gravação própria. [U.S. Copyright Office](https://www.copyright.gov/music-modernization/pre1972-soundrecordings/) · [Biblioteca de áudio do YouTube](https://support.google.com/youtube/answer/3376882?hl=en)

**YouTube e Content ID.** Licença para monetizar o vídeo e licença para reivindicar por Content ID precisam ser verificadas em separado. O Content ID requer direitos exclusivos no material de referência. Loops, músicas de biblioteca e ativos não exclusivos precisam de triagem antes de qualquer entrega pelo distribuidor. O YPP também avalia originalidade e autenticidade do canal, inclusive conteúdo repetitivo ou produzido em massa. Diferenciar os episódios com seleção musical, arranjo, gravação, cena e design sonoro próprios. Guardar a documentação e evitar promessas clínicas nos títulos. [Content ID](https://support.google.com/youtube/answer/1311402?hl=en) · [Políticas de monetização](https://support.google.com/youtube/answer/1311392?hl=en) · [Elegibilidade YPP](https://support.google.com/youtube/answer/72851?hl=en)

**Spotify, Apple Music e outras plataformas.** Quando houver gravações próprias e sinais de aderência no YouTube, separar faixas e EPs da versão audiovisual longa. Preparar ISRC, créditos e splits, capa e masters próprios. Comparar no momento da contratação comissão, taxa fixa, controle de catálogo, retirada e configuração do Content ID para evitar reivindicações sobre o próprio canal. Spotify e Apple Music recebem lançamentos por meio de distribuidores ou parceiros habilitados. No Spotify, uma faixa precisa atingir ao menos 1.000 streams nos 12 meses anteriores e um mínimo não divulgado de ouvintes únicos para participar do pool de royalties de gravação. Avaliar YouTube Music junto do distribuidor e Bandcamp se houver procura por venda direta. Nesta fase, manter a distribuição como hipótese de receita, sem contratar serviços. [Spotify for Artists](https://artists.spotify.com/en/get-started) · [Elegibilidade Spotify](https://support.spotify.com/us/artists/article/track-monetization-eligibility/) · [Parceiros Apple Music](https://artists.apple.com/partners/) · [YouTube Music](https://support.google.com/youtube/answer/7336634?hl=en) · [Bandcamp](https://bandcamp.com/pricing)

## Direção de arte e aprovação

Ambientes fotorrealistas e sofisticados exclusivamente à noite, céu quase preto, interiores âmbar contidos, perspectiva da cama, lareira arquitetônica quando aplicável, sem telas nem pessoas. Manter câmera fixa, movimento localizado e lento, e loop visual e sonoro sem transições bruscas. O foco musical informa composição, título e mix. O ambiente continua sendo parte da experiência editorial. Nenhuma publicação, compra ou renderização de três horas integra esta pesquisa.

## Operação na nuvem

O workflow [Cozy Dream Nights intelligence](../../../.github/workflows/cozy-music-intelligence.yml) valida a base em pull requests e prevê execução semanal no GitHub Actions às segundas às 10h17 de Brasília. O agendamento começa quando o arquivo estiver na branch padrão e Actions estiver habilitado. Cada execução semanal valida o snapshot versionado. Com a chave `YOUTUBE_API_KEY` configurada como secret, consulta apenas estatísticas públicas e guarda os CSVs como artefatos por 14 dias. Sem chave, a etapa registra que não houve atualização externa. O workflow não modifica branches, não publica conteúdo e não acessa dados privados do canal. Preserve campos privados em ambiente autorizado separado. [Agendamento do GitHub Actions](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule) · [Políticas de uso da API](https://developers.google.com/youtube/terms/developer-policies)

Quem mantém o catálogo pode reproduzir as validações com `python3 validate.py`. A descoberta inicial requer `lxml` e acesso ao índice público. O enriquecimento via YouTube Data API usa apenas a biblioteca padrão do Python.
