# Rodando o Terminal no Windows

1. Instale o Python 3.10, 3.11 ou 3.12 (marque "Add python.exe to PATH").
2. Confira o arquivo `.env` (ja preenchido com a API/WS do ngrok).
3. De duplo clique em `iniciar.bat`. Na primeira vez ele cria a `.venv` e instala as dependencias.

Dados e logs ficam em `data\` (`data\logs\terminal.log`).

Limitacoes no Windows (esperadas, nao afetam a compra):
- Tela de Wi-Fi e rotacao de tela dependem de `nmcli`/`xrandr` (Linux) e ficam indisponiveis; use as configuracoes do Windows.
- Metricas de CPU/memoria/temperatura da telemetria seguem vazias (leem `/proc`).
- `APP247_ENV=development` abre janela 1024x600. Use `production` para tela cheia.

## Terminal WEB de teste (beta)
1. Rode `iniciar.bat` uma vez (cria a .venv) e depois `iniciar_web.bat`.
2. Em outro terminal: `ngrok http 8090` e envie o link para os testadores.
3. Produtos: vazio em `.env` = demonstracao. Para ler os produtos reais (somente leitura), preencha
   `BETA_TERMINAL_ID` e `BETA_TERMINAL_TOKEN` com os dados de um terminal ja pareado.
Vendas e estoque do beta ficam em `data\beta_state.json` e NAO alteram o servidor nem o banco reais.

## Comprovante por WhatsApp (beta)
Depois de aprovar, a pagina do cliente mostra "ENVIAR COMPROVANTE NO WHATSAPP" (numero com DDD, teclado na tela).
O comprovante e FICTICIO. Formas de envio (nesta ordem):
1. CallMeBot (gratis, uso pessoal, envia so para o SEU numero, sem abrir o WhatsApp):
   - Adicione o contato do bot e envie "I allow callmebot to send me messages" (numero atual em https://www.callmebot.com/blog/free-api-whatsapp-messages/).
   - Voce recebe a APIKEY por WhatsApp. Preencha `CALLMEBOT_PHONE` (ex.: 5571988887777) e `CALLMEBOT_APIKEY` no `.env`.
   - So o numero ativado recebe por esse caminho.
2. API oficial da Meta: `WHATSAPP_CLOUD_TOKEN` e `WHATSAPP_PHONE_NUMBER_ID`.
3. Nada configurado: abre o WhatsApp com a mensagem pronta (wa.me).
