# MDM Governança: versão em Python

Conversão para Python do sistema **MDM (Modelo Distrital de Maturidade em Governança Pública)**,
que estava em TypeScript no repositório `mdm-governanca`. O banco MySQL foi trocado por
arquivos JSON na pasta `dados/`.

## As telas

O sistema tem as mesmas telas do original, no navegador:

| Endereço | Tela | Era no original |
|---|---|---|
| `/` | Início: avaliação em andamento, consulta por órgão, tabela de diagnósticos | `Home.tsx` |
| `/respondente` | Dados de quem responde (nome, e-mail, cargo, órgão, processo SEI) | `RespondentInfo.tsx` |
| `/questionario` | Práticas de cada dimensão, nota de 0 a 5 e evidência (salva a cada clique) | `Questionnaire.tsx` |
| `/resultados` | Resultado parcial, antes de finalizar | `Results.tsx` |
| `/dashboard` | Evolução das minhas avaliações, nível de maturidade e matriz de KPAs da última avaliação | `Dashboard.tsx` |
| `/relatorio/<id>` | Relatório completo, com gráficos, nível de maturidade, matriz de KPAs, próximo degrau e versão para imprimir/PDF | `ReportView.tsx` |

**Quem é o usuário?** No Google Cloud, a pessoa entra com a conta Google e é identificada
pelo e-mail (veja "Login com conta Google"). No seu computador, sem login, cada navegador
recebe um número guardado num cookie.

## Estrutura

```
MDM/
├── dados/                      tabelas em JSON
│   ├── dimensoes.json          3 dimensões (Governança, Ambiental, Social)
│   ├── modelo.json             versão do modelo em uso (CBMDF-2026)
│   ├── criterios.json          25 critérios
│   ├── praticas.json           79 práticas (com o código, ex.: "1.1.1")
│   ├── orgaos.json             105 órgãos do GDF
│   ├── niveis_maturidade.json  níveis 0 a 5
│   ├── kpas.json               matriz de KPAs: 6 elementos × níveis 2 a 5, 35 KPAs
│   └── diagnosticos.json       faixas de nota (Otimizado, Sustentado, Básico, Limitado)
├── mdm/
│   ├── calculo.py              regras de cálculo          (era shared/mdm.ts)
│   ├── repositorio.py          leitura/gravação dos JSON  (era server/db.ts)
│   ├── resultado.py            resultado completo         (era server/mdm.ts)
│   ├── respondente.py          validação do respondente   (era RespondentInfo.tsx)
│   ├── paginas.py              rotas das telas            (era client/src/pages/)
│   ├── matriz.py               matriz de KPAs e nível de maturidade (novo)
│   ├── graficos.py             gráficos em SVG            (era a biblioteca recharts)
│   └── usuario.py              identifica o navegador     (substitui o login OAuth)
├── templates/                  HTML das telas
├── static/estilo.css           visual das telas
├── questionario.py             questionário no terminal
├── api.py                      inicia o sistema (telas + API) (era server/routers.ts)
├── scripts/importar_planilha.py troca o modelo pelo de uma planilha
├── scripts/atualizar_google_cloud.sh publica a versão do GitHub no Google Cloud
└── tests/                      testes                     (era server/mdm.test.ts)
```

Quando o sistema é usado, ele cria mais três arquivos em `dados/`: `avaliacoes.json`
(as notas), `resultados.json` (avaliações finalizadas) e `respondentes_pendentes.json`.

## Como rodar

Precisa do Python 3.9 ou mais novo.

```bash
# 1. Responder o questionário no terminal (não precisa instalar nada)
python questionario.py

# 2. Rodar os testes
pip install pytest
python -m pytest

# 3. Abrir o sistema web (telas + API)
pip install -r requirements.txt
python api.py
# abra http://localhost:5000 no navegador
```

## Regras de cálculo

1. Cada **prática** recebe uma nota de 0 a 5 (0 = "Não se aplica").
2. **Critério** = média das práticas, **sem contar as notas 0**.
3. **Dimensão** = média dos critérios.
4. **Nota final** = média **ponderada** das dimensões: Governança tem peso 2, Ambiental peso 1
   e Social peso 1, ou seja, nMDM = (2 × Governança + 1 × Ambiental + 1 × Social) ÷ 4.
   Os pesos ficam no campo `peso` de `dados/dimensoes.json`. As avaliações finalizadas
   antes dos pesos mantêm a nota da época (média simples) e o relatório avisa isso.
5. **Diagnóstico**: 4 ou mais = Otimizado; de 3 a 3,99 = Sustentado; de 2 a 2,99 = Básico; abaixo de 2 = Limitado.

## Nível de maturidade e matriz de KPAs

Além da nota final, o Dashboard e o Relatório mostram o **nível de maturidade** do órgão,
numa escada de 5 níveis inspirada no CMM e no IA-CM: 1 Inicial, 2 Estruturado,
3 Integrado, 4 Gerenciado e 5 Otimizado.

As 79 práticas do questionário estão agrupadas em **35 KPAs** (Áreas-Chave de Processo),
organizadas numa matriz de **6 elementos** (Liderança, Estratégia, Controle, Integridade,
Ambiental, Social) × **níveis 2 a 5**. A matriz fica em `dados/kpas.json`: para mudar
quais práticas formam cada KPA, edite a lista `praticas` (pelo código, ex.: `"1.1.1"`).
Cada prática deve aparecer em uma única KPA (o teste `tests/test_matriz.py` confere).
No modelo CBMDF, o elemento **Controle** não tem KPA no nível 5: a prática que formava a
antiga C5.1 (gestão de riscos das práticas de governança) saiu do modelo. A KPA A3.2
(redução de consumo) também saiu, pelo mesmo motivo; os indicadores de consumo continuam
na A4.1. Sem KPA no nível 5, o elemento chega ao 5 quando as KPAs dos níveis 2 a 4 estão
institucionalizadas.

1. **Situação da KPA**, pelas notas das suas práticas (sem as notas 0):
   - Institucionalizada: média ≥ 4,5 e menor nota ≥ 4
   - Atendida: média ≥ 4,0 e menor nota ≥ 3
   - Parcial: média ≥ 3,0, sem chegar a Atendida
   - Não atendida: média abaixo de 3,0
   - Se todas as práticas forem 0, a KPA fica "Não se aplica" e não impede a subida.
2. **Nível de cada elemento**: sobe um degrau de cada vez (2, 3, 4) enquanto todas as KPAs
   do degrau estiverem atendidas. Para o nível 5, as KPAs dos níveis 2 a 4 precisam estar
   institucionalizadas e as do nível 5, atendidas.
3. **Nível do órgão** = o menor nível entre os 6 elementos.

O Relatório também lista o **próximo degrau**: as KPAs que faltam para o órgão subir de
nível, que são as prioridades do Plano de Ação. O cálculo usa as notas já gravadas, então
funciona também para as avaliações finalizadas antes desta versão.

O nível de maturidade e o diagnóstico pela nota são coisas diferentes: um órgão pode ter
nota alta ("Otimizado") e ainda estar no nível 2, se alguma KPA de base estiver fraca.

## Rotas da API

| Método | Rota | O que faz |
|---|---|---|
| GET | `/api/dimensoes` | lista as dimensões |
| GET | `/api/dimensoes/<id>/criterios` | critérios de uma dimensão |
| GET | `/api/dimensoes/<id>/praticas` | práticas de uma dimensão |
| GET | `/api/orgaos` | órgãos do GDF |
| GET | `/api/resultados?orgao=texto` | avaliações finalizadas (filtro opcional) |
| GET | `/api/resultados/<id>` | relatório de uma avaliação |
| POST | `/api/avaliacoes` | grava a nota de uma prática* |
| GET / DELETE | `/api/avaliacoes` | minhas notas / apagar para recomeçar* |
| GET | `/api/calcular-resultado` | calcula sem gravar* |
| GET | `/api/avaliacao-pendente` | avaliação em andamento* |
| POST | `/api/respondente` | grava os dados do respondente* |
| POST | `/api/finalizar` | calcula e grava o resultado* |

\* Rotas do usuário: usam o cookie do navegador ou o cabeçalho `X-User-Id`.

## O que ficou diferente do original

- **Login**: o original usa OAuth da plataforma Manus. Aqui, no Google Cloud, o login é com
  conta Google pelo IAP (veja "Login com conta Google"). No seu computador, sem IAP, cada
  navegador é um usuário (cookie) e a API aceita o cabeçalho `X-User-Id`.
- **Telas**: refeitas em HTML (Flask + Jinja), com o mesmo fluxo e visual do original.
  A exportação para Excel não foi feita; o relatório pode ser salvo em PDF pelo botão Imprimir.
- **Modelo em uso: CBMDF-2026**, da planilha *Avaliação_evidências_CBMDF.xlsx*: 3 dimensões,
  25 critérios (16 em Governança, 4 em Ambiental, 5 em Social) e 79 práticas, com o texto
  exatamente como na planilha (só os espaços duplos foram tirados e a quebra de linha do
  critério 1.1 virou " - "). É o único formato de planilha aceito pelo sistema. A planilha
  não traz fórmulas; o cálculo segue as regras descritas em "Regras de cálculo".
- **Textos dos níveis por prática** (`nivel_descricoes`): ainda estão `null`. Eles vinham da
  planilha *MDM-GPEMLISTA.xlsx*, que não está no repositório.
- **Processo SEI**: além de obrigatório, agora é conferido o formato `00000-00000000/0000-00`.
- Os ids são renumerados a cada modelo (hoje: práticas 1 a 79). Use o campo `codigo` da
  prática para cruzar com outras fontes.

## Trocar o modelo (práticas) a partir de uma planilha

O único formato aceito é o da planilha do CBMDF (*Avaliação_evidências_CBMDF.xlsx*):

| | A | B | C |
|---|---|---|---|
| **Linha 1** | DIMENSÃO | CRITÉRIO | PRÁTICAS |
| **Linha 2 em diante** | dimensão (pode ser mesclada) | critério (pode ser mesclado) | uma prática por linha, começando pelo código (ex.: `1.1.1 ...`) |

```bash
pip install openpyxl
python scripts/importar_planilha.py "Avaliação_evidências_CBMDF.xlsx" CBMDF-2027
```

O último argumento é o nome da nova versão do modelo. Se a planilha estiver em outro
formato, o script para e explica o que está errado.

Depois de trocar o modelo, revise `dados/kpas.json`: cada prática precisa estar em uma única
KPA (o teste `tests/test_matriz.py` avisa o que falta).

O que acontece com os dados quando o sistema inicia com um modelo novo (`mdm/migracao.py`):
- **Avaliações finalizadas**: não mudam. O relatório mostra as notas da época; o nível de
  maturidade e a matriz de KPAs aparecem só nas avaliações do modelo atual.
- **Avaliações em andamento**: as notas são apagadas, porque os números das práticas mudam
  e a nota ficaria na prática errada. Antes, é feita uma cópia em
  `avaliacoes_backup_<versão>.json`. Os dados do respondente continuam preenchidos.

## Rodar no Google Cloud

Há dois jeitos. O **Cloud Shell** serve para usar os scripts (questionário no terminal,
importar planilha). O **Cloud Run** serve para deixar a API no ar com um endereço na internet.

### Opção 1: Cloud Shell (mais simples, para testar)

1. Abra https://console.cloud.google.com e clique no ícone **Ativar o Cloud Shell** (`>_`), no alto à direita.
2. Rode:
   ```bash
   git clone https://github.com/amelorios/MDM.git
   cd MDM
   python3 questionario.py          # questionário no terminal
   pip install -r requirements.txt  # só se for usar a API ou importar planilha
   python3 -m pytest                # opcional: roda os testes
   ```
Os arquivos ficam na sua pasta pessoal do Cloud Shell, mas ele é para uso pessoal e testes,
não para deixar um sistema no ar.

### Opção 2: Cloud Run (API no ar)

Rode no Cloud Shell, dentro da pasta `MDM` (baixada com o `git clone` acima). Troque `MEU-PROJETO` pelo id do seu projeto
e `mdm-dados-seec` por um nome de bucket que ainda não exista no Google Cloud.

```bash
# 1. Escolher o projeto
gcloud config set project MEU-PROJETO
REGIAO=southamerica-east1          # São Paulo
BUCKET=mdm-dados-seec

# 2. Ativar as APIs (isso também cria a conta de serviço usada no passo 4)
gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com
NUMERO=$(gcloud projects describe $(gcloud config get-value project) --format="value(projectNumber)")
CONTA="$NUMERO-compute@developer.gserviceaccount.com"
gcloud iam service-accounts describe $CONTA   # se der "does not exist", espere 1 minuto e repita

# 3. Criar o bucket e dar ao Cloud Run permissão de ler e gravar nele
gcloud storage buckets create gs://$BUCKET --location=$REGIAO
gcloud storage buckets add-iam-policy-binding gs://$BUCKET \
  --member="serviceAccount:$CONTA" --role="roles/storage.objectUser"

# 4. Dar permissão para montar o sistema a partir do código
gcloud projects add-iam-policy-binding $(gcloud config get-value project) \
  --member="serviceAccount:$CONTA" --role="roles/run.builder"

# 5. Publicar (espere 2 minutos depois do passo 4; responda "y" se ele perguntar algo)
gcloud run deploy mdm-api --source . --region $REGIAO \
  --no-allow-unauthenticated \
  --max-instances 1 \
  --update-env-vars MDM_PASTA_DADOS=/mnt/dados \
  --add-volume name=dados,type=cloud-storage,bucket=$BUCKET \
  --add-volume-mount volume=dados,mount-path=/mnt/dados

# 6. Testar pelo terminal (o comando acima mostra a "Service URL")
URL=$(gcloud run services describe mdm-api --region $REGIAO --format="value(status.url)")
curl -H "Authorization: Bearer $(gcloud auth print-identity-token)" $URL/api/dimensoes
```

Para **abrir as telas** antes de ligar o login Google, rode no Cloud Shell
`gcloud run services proxy mdm-api --region $REGIAO --port 8080`, clique em
**Visualização na Web → Visualizar na porta 8080** e use o sistema nessa aba.
Depois de ligar o login (seção abaixo), use direto o endereço `...run.app`.

Por que essas opções:
- **Bucket**: o disco do Cloud Run é apagado sempre que o serviço reinicia. Sem o bucket,
  as notas e os resultados se perderiam.
- **`--max-instances 1`**: os dados são arquivos JSON, sem controle de gravações ao mesmo
  tempo. Com uma instância só, não há duas cópias do sistema gravando o mesmo arquivo.
- **`--no-allow-unauthenticated`**: o acesso fica fechado. Para liberar às pessoas, use o
  login com conta Google (seção abaixo), e não o acesso público.
- **`--update-env-vars`** (e não `--set-env-vars`): acrescenta a variável sem apagar as
  outras, como as do login Google.

### Atualizar o sistema (depois da primeira publicação)

No Cloud Shell, rode:

```bash
cd ~/MDM
git pull
bash scripts/atualizar_google_cloud.sh
```

O script baixa a versão nova do GitHub, roda os testes (se algum falhar, não publica),
copia os dados do bucket para `~/mdm-copias/` no Cloud Shell, publica no Cloud Run sem
mexer no login, no bucket e nas variáveis, e confere se tudo continua configurado.

### Login com conta Google (IAP)

O login usa o **IAP (Identity-Aware Proxy)** do Google. Quem abre o endereço `...run.app`
vê a tela de login do Google, e só entram as contas autorizadas. O IAP envia ao sistema um
"crachá" assinado com o e-mail da pessoa; o sistema confere a assinatura (`mdm/usuario.py`)
e guarda as avaliações pelo e-mail. Assim, cada pessoa vê as próprias avaliações em
qualquer computador. O botão **Sair** fica no topo da tela.

**1. Ligar o IAP no serviço (pelo console)**

1. No console, abra **Cloud Run**, clique em **mdm-api** e vá na aba **Segurança**.
2. Em autenticação, marque **Identity-Aware Proxy (IAP)** e salve. Se o console pedir para
   ativar a API do IAP ou configurar a tela de consentimento, aceite.

**2. Permitir pessoas de fora da organização do projeto (quase sempre necessário)**

O login padrão do IAP só aceita contas da mesma organização Google do projeto. Para aceitar
outras contas (por exemplo, e-mails `@df.gov.br` ou `@gmail.com`):

1. Abra **Segurança → Identity-Aware Proxy**, aba **Aplicativos**. Na linha do **mdm-api**,
   clique em **⋮ → Configurações**, escolha **OAuth personalizado → Gerar credenciais
   automaticamente** e salve.
2. Abra **Google Auth Platform → Público-alvo**: o tipo de usuário deve ser **Externo**.
   Clique em **Publicar app** para ficar **Em produção**. Em modo "Teste", só entram até
   100 pessoas cadastradas como testadoras.

**3. Comandos no Cloud Shell**

```bash
REGIAO=southamerica-east1
PROJETO=$(gcloud config get-value project)
NUMERO=$(gcloud projects describe $PROJETO --format="value(projectNumber)")

# Deixar o IAP chamar o sistema
gcloud services enable iap.googleapis.com
gcloud services identity create --service=iap.googleapis.com --project=$PROJETO
gcloud run services add-iam-policy-binding mdm-api --region=$REGIAO \
  --member=serviceAccount:service-$NUMERO@gcp-sa-iap.iam.gserviceaccount.com \
  --role=roles/run.invoker

# Ligar a conferência do crachá no sistema
gcloud run services update mdm-api --region=$REGIAO \
  --update-env-vars IAP_AUDIENCE=/projects/$NUMERO/locations/$REGIAO/services/mdm-api
```

**4. Dizer quem pode entrar** (escolha um jeito)

```bash
# Jeito A: pessoa por pessoa (repita para cada e-mail)
gcloud iap web add-iam-policy-binding --region=$REGIAO --resource-type=cloud-run --service=mdm-api \
  --role=roles/iap.httpsResourceAccessor --member=user:fulano@economia.df.gov.br

# Jeito B: qualquer conta Google com e-mail do GDF
gcloud iap web add-iam-policy-binding --region=$REGIAO --resource-type=cloud-run --service=mdm-api \
  --role=roles/iap.httpsResourceAccessor --member=allAuthenticatedUsers
gcloud run services update mdm-api --region=$REGIAO --update-env-vars DOMINIOS_PERMITIDOS=df.gov.br
```

No jeito B, o Google deixa entrar qualquer conta, e o próprio sistema recusa quem não tiver
e-mail terminado em `df.gov.br` (ou num subdomínio, como `economia.df.gov.br`).

Para ver quem tem acesso: `gcloud iap web get-iam-policy --region=$REGIAO --resource-type=cloud-run --service=mdm-api`.
Para tirar alguém, use `remove-iam-policy-binding` no lugar de `add-iam-policy-binding`.

**Atenção:** a pessoa precisa ter uma **conta Google** com aquele e-mail. Se o e-mail do
órgão não for do Google (por exemplo, Outlook), ela pode criar uma conta Google usando o
e-mail de trabalho em https://accounts.google.com/signup, na opção "usar meu endereço de
e-mail atual".

### Publicar sozinho a cada mudança no GitHub (opcional)

Depois do primeiro deploy, dá para fazer o Cloud Run publicar sozinho sempre que houver
um commit novo na branch `main`:

1. No console, abra **Cloud Run**, clique no serviço **mdm-api** e depois em
   **Configurar implantação contínua** (*Set up Continuous Deployment*).
2. Escolha **GitHub**, autorize o acesso e selecione o repositório **amelorios/MDM**.
3. Em **Branch**, deixe `^main$`; em **Tipo de build**, escolha **Google Cloud Buildpacks**.
4. Salve. A partir daí, cada `git push` na `main` gera uma versão nova.

Sem isso, para publicar uma versão nova basta rodar `git pull` no Cloud Shell e repetir o comando do passo 5. Para ver os erros:
`gcloud run services logs read mdm-api --region $REGIAO`.
