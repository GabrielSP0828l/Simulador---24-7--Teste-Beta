# Terminal 24/7 - Beta no Firebase (sem PC ligado, sem cartao)

Usa o plano gratuito Spark: Hosting (paginas) + Firestore (estoque e pagamentos). Nao tem servidor para "dormir".

## Publicar (uma vez)
1. Instale o Node.js LTS (nodejs.org) e, no terminal: `npm install -g firebase-tools`
2. Em console.firebase.google.com: **Adicionar projeto** (plano Spark, nao pede cartao).
3. **Build > Firestore Database > Criar banco de dados** (pode ser "modo de producao"; as regras sao publicadas no passo 6). Regiao sugerida: `southamerica-east1`.
4. **Configuracoes do projeto > Seus apps > Web (</>)**: registre o app e copie o `firebaseConfig`.
5. Cole esses valores em `public/config.js` (apiKey, projectId etc.).
6. Nesta pasta (`firebase_beta`):
   ```
   firebase login
   firebase use --add        (escolha o projeto)
   firebase deploy --only hosting,firestore
   ```
7. O link sera `https://SEU-PROJETO.web.app`. E so enviar aos colegas.

## Como funciona
- Produtos de demonstracao sao criados no Firestore no primeiro acesso.
- Venda, estoque e pagamento (PIX/debito/credito) funcionam como na versao Python; o QR abre `/pay/<id>`.
- "Reiniciar estoque de teste" (tela inicial) volta o estoque ao inicial para TODOS.
- Comprovante: abre o WhatsApp com a mensagem pronta (nao ha envio automatico nesta versao).
- `public/config.js` vazio = modo local (so no navegador, para ver as telas).

## Avisos
- As regras do Firestore (`firestore.rules`) sao abertas: qualquer pessoa com o link pode mexer nos dados de TESTE. Nao use dados reais e apague o projeto ao terminar.
- Limites gratis do Firestore: 20 mil gravacoes e 50 mil leituras por dia.
- As bibliotecas vem de CDN (firebase 11.0.2 no gstatic e qrcode-generator 1.4.4 no jsDelivr). Se uma versao sair do ar, o QR/banco deixam de carregar e e preciso trocar a versao em `public/app.js` e `public/index.html`.
