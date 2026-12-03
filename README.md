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
| `/dashboard` | Evolução das minhas avaliações | `Dashboard.tsx` |
| `/relatorio/<id>` | Relatório completo, com gráficos e versão para imprimir/PDF | `ReportView.tsx` |

**Quem é o usuário?** O original usa o login da plataforma Manus. Aqui, cada navegador recebe
um número guardado num cookie, e a pessoa continua a avaliação de onde parou no mesmo
navegador. Não há senha: o controle de quem acessa é feito pelo Google Cloud (veja abaixo).

## Estrutura

```
MDM/
├── dados/                      tabelas em JSON
│   ├── dimensoes.json          3 dimensões (Governança, Ambiental, Social)
│   ├── criterios.json          31 critérios
│   ├── praticas.json           90 práticas (com o código, ex.: "1.1.1")
│   ├── orgaos.json             105 órgãos do GDF
│   ├── niveis_maturidade.json  níveis 0 a 5
│   └── diagnosticos.json       faixas de nota (Otimizado, Sustentado, Básico, Limitado)
├── mdm/
│   ├── calculo.py              regras de cálculo          (era shared/mdm.ts)
│   ├── repositorio.py          leitura/gravação dos JSON  (era server/db.ts)
│   ├── resultado.py            resultado completo         (era server/mdm.ts)
│   ├── respondente.py          validação do respondente   (era RespondentInfo.tsx)
│   ├── paginas.py              rotas das telas            (era client/src/pages/)
│   ├── graficos.py             gráficos em SVG            (era a biblioteca recharts)
│   └── usuario.py              identifica o navegador     (substitui o login OAuth)
├── templates/                  HTML das telas
├── static/estilo.css           visual das telas
├── questionario.py             questionário no terminal
├── api.py                      inicia o sistema (telas + API) (era server/routers.ts)
├── scripts/importar_planilha.py atualiza os JSON a partir da planilha de avaliação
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
4. **Nota final** = média das dimensões.
5. **Diagnóstico**: 4 ou mais = Otimizado; de 3 a 3,99 = Sustentado; de 2 a 2,99 = Básico; abaixo de 2 = Limitado.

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

- **Login**: o original usa OAuth da plataforma Manus. Aqui cada navegador é um usuário
  (cookie). Na API, também dá para informar o usuário pelo cabeçalho `X-User-Id`.
- **Telas**: refeitas em HTML (Flask + Jinja), com o mesmo fluxo e visual do original.
  A exportação para Excel não foi feita; o relatório pode ser salvo em PDF pelo botão Imprimir.
- **Lista de práticas**: vem da planilha *Avaliação MDM SEEC 2026*, e não mais dos scripts
  do repositório (só 16 das 89 práticas antigas tinham o mesmo texto). São 90 práticas, com
  acentos e com a fórmula de cada indicador. O cálculo foi conferido com a planilha: dá
  exatamente as mesmas notas (autoavaliação 3,6705 e avaliação externa 3,1720).
- **Textos dos níveis por prática** (`nivel_descricoes`): ainda estão `null`. Eles vinham da
  planilha *MDM-GPEMLISTA.xlsx*, que não está no repositório.
- **Processo SEI**: além de obrigatório, agora é conferido o formato `00000-00000000/0000-00`.
- Os ids foram renumerados (dimensões 1 a 3, critérios 1 a 31, práticas 1 a 90). Use o campo
  `codigo` da prática para cruzar com outras fontes, porque as notas gravadas no MySQL antigo
  apontam para a lista antiga de práticas.

## Atualizar as práticas a partir de uma planilha

```bash
pip install openpyxl
python scripts/importar_planilha.py "Avaliação MDM SEEC 2026.xlsx"
```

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
  --set-env-vars MDM_PASTA_DADOS=/mnt/dados \
  --add-volume name=dados,type=cloud-storage,bucket=$BUCKET \
  --add-volume-mount volume=dados,mount-path=/mnt/dados

# 6. Testar pelo terminal (o comando acima mostra a "Service URL")
URL=$(gcloud run services describe mdm-api --region $REGIAO --format="value(status.url)")
curl -H "Authorization: Bearer $(gcloud auth print-identity-token)" $URL/api/dimensoes
```

Para **abrir as telas** com o acesso fechado, rode no Cloud Shell
`gcloud run services proxy mdm-api --region $REGIAO --port 8080`, clique em
**Visualização na Web → Visualizar na porta 8080** e use o sistema nessa aba.

Por que essas opções:
- **Bucket**: o disco do Cloud Run é apagado sempre que o serviço reinicia. Sem o bucket,
  as notas e os resultados se perderiam.
- **`--max-instances 1`**: os dados são arquivos JSON, sem controle de gravações ao mesmo
  tempo. Com uma instância só, não há duas cópias do sistema gravando o mesmo arquivo.
- **`--no-allow-unauthenticated`**: o sistema não tem senha própria. Assim, só quem tem
  permissão no projeto Google consegue acessar. Se tirar essa proteção, qualquer pessoa com
  o link poderá responder avaliações e ver todos os relatórios.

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
