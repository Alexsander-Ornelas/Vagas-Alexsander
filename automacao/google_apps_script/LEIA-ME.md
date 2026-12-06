# Parte do Gmail (Google Apps Script) — configurar uma vez (uns 10 minutos)

Roda dentro da sua conta Google, de graça e sem o Claude:
- **de 2 em 2 horas**: lê os e-mails das candidaturas e atualiza a aba Status do site (recusa, vaga cancelada, teste/entrevista,
  confirmação, banco de talentos; candidatura feita por fora para uma vaga do site sai de Vagas; "Aguardando" com +30 dias vira "Encerrada sem retorno");
- **às 23h**: manda o e-mail "Vagas Aplicadas pelo site" (com, no fim, os e-mails que as regras não souberam classificar, para você olhar).
Só lê e-mails (não apaga, não responde, não marca nada) e só manda o e-mail das 23h para você mesmo.

## 1. Chave do GitHub (só para o repositório do site)
1. Abra https://github.com/settings/personal-access-tokens/new
2. Token name: `Apps Script vagas` · Expiration: 1 ano · Repository access: **Only select repositories** → `Vagas-Alexsander`
3. Permissions → Repository permissions → **Contents: Read and write**
4. **Generate token** e copie (aparece uma vez só). Não mande para ninguém nem cole no chat.

## 2. Criar o projeto no Google
1. Abra https://script.google.com → **Novo projeto** → renomeie para `Automação Vagas`.
2. Apague o conteúdo de `Código.gs` e cole o conteúdo de **Codigo.gs** (este arquivo da pasta).
3. Engrenagem (**Configurações do projeto**):
   - marque **Mostrar arquivo de manifesto "appsscript.json" no editor** e cole nele o conteúdo de **appsscript.json**;
   - em **Propriedades do script** → Adicionar: nome `GITHUB_TOKEN`, valor = a chave do passo 1 → Salvar.
4. Volte ao editor, escolha a função **instalar** na barra de cima e clique **Executar**. O Google vai pedir autorização
   (ler Gmail, enviar e-mail para você, acessar o GitHub): clique em Avançado → Acessar Automação Vagas → Permitir.
5. Teste: escolha **testarResumo** → Executar (chega o e-mail "Vagas Aplicadas pelo site"). Depois **atualizarStatusPeloEmail** → Executar
   (em **Execuções** aparece o que mudou).

Pronto. Para desligar: menu **Acionadores** (relógio) → apagar os dois acionadores.
