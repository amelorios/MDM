#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# Atualiza o sistema MDM no Google Cloud Run com a versão do GitHub.
#
# Como usar (no Cloud Shell):
#     cd ~/MDM
#     git pull
#     bash scripts/atualizar_google_cloud.sh
#
# O que ele faz:
#   1. Baixa a versão mais nova do GitHub (git pull).
#   2. Roda os testes. Se algum falhar, para sem publicar nada.
#   3. Copia os dados atuais do bucket para o Cloud Shell (cópia de segurança).
#   4. Publica a versão nova no Cloud Run, mantendo login, bucket e variáveis.
#   5. Confere se o login Google e a pasta de dados continuam configurados.
#
# Pode mudar estas opções antes do comando, por exemplo:
#     REGIAO=southamerica-east1 SERVICO=mdm-api SEM_TESTES=1 bash scripts/atualizar_google_cloud.sh
# ---------------------------------------------------------------------------
set -euo pipefail

REGIAO="${REGIAO:-southamerica-east1}"
SERVICO="${SERVICO:-mdm-api}"
SEM_TESTES="${SEM_TESTES:-0}"

verde()    { printf '\033[32m%s\033[0m\n' "$*"; }
amarelo()  { printf '\033[33m%s\033[0m\n' "$*"; }
vermelho() { printf '\033[31m%s\033[0m\n' "$*"; }
etapa()    { printf '\n\033[1m== %s ==\033[0m\n' "$*"; }
parar()    { vermelho "ERRO: $*"; exit 1; }

# Roda a partir da pasta do projeto, onde quer que o script seja chamado
cd "$(dirname "$0")/.."
[ -f api.py ] && [ -f requirements.txt ] || parar "Rode este script de dentro da pasta MDM (cd ~/MDM)."

PROJETO="$(gcloud config get-value project 2>/dev/null)"
[ -n "$PROJETO" ] || parar "Nenhum projeto escolhido. Rode: gcloud config set project SEU-PROJETO"

etapa "1/5 Baixando a versão mais nova do GitHub"
git pull --ff-only || parar "Não consegui atualizar a pasta. Se você mudou arquivos aqui, rode 'git status' e me mostre."
git log -1 --format='Versão: %h - %s (%cd)' --date=format:'%d/%m/%Y %H:%M'
python3 -c "import json; m = json.load(open('dados/modelo.json')); print('Modelo MDM:', m['versao'], '-', m['planilha'])"

etapa "2/5 Rodando os testes"
if [ "$SEM_TESTES" = "1" ]; then
  amarelo "Testes pulados (SEM_TESTES=1)."
else
  AMBIENTE="${HOME}/.mdm-venv"
  [ -d "$AMBIENTE" ] || python3 -m venv "$AMBIENTE"
  "$AMBIENTE/bin/pip" install --quiet --disable-pip-version-check -r requirements.txt pytest
  "$AMBIENTE/bin/python" -m pytest -q -p no:cacheprovider || parar "Algum teste falhou. Nada foi publicado."
  verde "Todos os testes passaram."
fi

etapa "3/5 Cópia de segurança dos dados"
if ! gcloud run services describe "$SERVICO" --region "$REGIAO" --format='value(metadata.name)' >/dev/null 2>&1; then
  parar "Não achei o serviço $SERVICO na região $REGIAO do projeto $PROJETO."
fi
CONFIG="$(gcloud run services describe "$SERVICO" --region "$REGIAO" --format=json)"
BUCKET="$(printf '%s' "$CONFIG" | python3 -c '
import json, sys
servico = json.load(sys.stdin)
for volume in servico["spec"]["template"]["spec"].get("volumes", []):
    atributos = (volume.get("csi") or {}).get("volumeAttributes") or {}
    if atributos.get("bucketName"):
        print(atributos["bucketName"]); break
')"
if [ -n "$BUCKET" ]; then
  COPIA="${HOME}/mdm-copias/$(date +%Y-%m-%d_%H%M)"
  mkdir -p "$COPIA"
  if gcloud storage cp --recursive "gs://${BUCKET}/*" "$COPIA/" --quiet 2>/dev/null; then
    verde "Dados do bucket $BUCKET copiados para $COPIA"
  else
    amarelo "O bucket $BUCKET ainda está vazio (ou não pude copiar). Seguindo."
  fi
else
  amarelo "Este serviço não usa bucket: as respostas se perdem quando ele reinicia. Veja o README."
fi

etapa "4/5 Publicando no Cloud Run (leva alguns minutos)"
# Sem --set-env-vars e sem --add-volume: assim o login, o bucket e as variáveis
# que já estão configurados continuam como estão.
gcloud run deploy "$SERVICO" --source . --region "$REGIAO" --quiet

etapa "5/5 Conferindo a configuração"
CONFIG="$(gcloud run services describe "$SERVICO" --region "$REGIAO" --format=json)"
printf '%s' "$CONFIG" | python3 -c '
import json, sys
servico = json.load(sys.stdin)
variaveis = {v["name"]: v.get("value", "") for c in servico["spec"]["template"]["spec"]["containers"] for v in c.get("env", [])}
anotacoes = servico["metadata"].get("annotations", {})
iap = any("iap" in chave.lower() and str(valor).lower() == "true" for chave, valor in anotacoes.items())
avisos = 0
def mostra(ok, texto, dica):
    global avisos
    if ok:
        print("  \033[32m✓\033[0m " + texto)
    else:
        avisos += 1
        print("  \033[33m!\033[0m " + texto + " -> " + dica)
mostra("MDM_PASTA_DADOS" in variaveis, "Pasta de dados (bucket): " + variaveis.get("MDM_PASTA_DADOS", "não configurada"),
       "veja \"Opção 2: Cloud Run\" no README")
mostra("IAP_AUDIENCE" in variaveis, "Conferência do login Google (IAP_AUDIENCE)",
       "veja \"Login com conta Google\" no README")
mostra(iap, "IAP ligado no serviço", "confira em Cloud Run > " + servico["metadata"]["name"] + " > Segurança")
if variaveis.get("DOMINIOS_PERMITIDOS"):
    print("  · Domínios permitidos: " + variaveis["DOMINIOS_PERMITIDOS"])
sys.exit(1 if avisos else 0)
' && verde "Configuração conferida." || amarelo "Há avisos acima. O sistema foi publicado, mas confira esses pontos."

URL="$(gcloud run services describe "$SERVICO" --region "$REGIAO" --format='value(status.url)')"
echo
verde "Pronto! Sistema atualizado: $URL"
echo "Se o modelo de práticas mudou, as avaliações em andamento foram descartadas (com cópia no bucket)."
echo "Para ver quantas foram descartadas:"
echo "  gcloud run services logs read $SERVICO --region $REGIAO --limit 100 | grep 'Modelo MDM mudou'"
