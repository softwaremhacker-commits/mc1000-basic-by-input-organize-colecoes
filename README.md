# Organize as suas coleções — MC-1000

Conversão do programa **“Organize as suas coleções”** da revista
**INPUT** (edição brasileira, Editora Nova Cultural, 1986),
**fascículo 4, páginas 68–75, e fascículo 5, páginas 81–85
(Aplicações)**, para o **CCE MC-1000**, parte do conjunto
**“MC 1000 - BASIC by INPUT”** — os programas BASIC completos da
revista convertidos em sequências, na ordem de aparição. As duas
partes da revista (arquivo de dados; depois busca, modificação e
apagamento) viraram um programa só.

É uma **implementação original em BASIC**, escrita para o MC-1000
recriando a função do programa da revista: **nenhuma listagem da
INPUT foi transcrita ou traduzida linha a linha**. A fonte é
creditada acima; o código é novo e listável/editável
(`organize-colecoes.bas`), como as listagens da revista eram
feitas para digitar.

![Lista de registros](https://github.com/softwaremhacker-commits/mc1000-basic-by-input-organize-colecoes/releases/download/v1.0/preview.png)

## O arquivo de coleção

Um fichário para a coleção — selos, moedas, discos, livros,
receitas: cada registro tem três campos fixos:

1. **ITEM/NOME** — até 24 caracteres;
2. **TIPO/ANO** — até 14 caracteres;
3. **OBS/VALOR** — até 20 caracteres.

**Limite: 50 registros** (declarado também na tela do menu).
Campo mais longo que o máximo é cortado no limite; arquivo cheio
avisa “ARQUIVO CHEIO!” e volta ao menu, sem erro. Os campos são
guardados em maiúsculas. Evite vírgula nos campos (é o separador
do `INPUT`).

Menu numerado (digite o número e RETURN):

- **1 - INCLUIR REGISTRO** — pede os três campos e já oferece o
  próximo registro; ITEM vazio (só RETURN) volta ao menu.
- **2 - LISTAR REGISTROS** — lista numerada, 3 registros por
  tela; RETURN continua, `M` volta ao menu.
- **3 - BUSCAR POR NOME** — procura um **trecho** do nome
  (maiúsculas, em qualquer posição) e mostra os registros que
  contêm o trecho, com o total de achados.
- **4 - MODIFICAR REGISTRO** — pelo número da lista/busca;
  mostra o registro, pede o campo (1, 2 ou 3) e o novo valor
  (vazio mantém); `0` volta ao menu.
- **5 - APAGAR REGISTRO** — pelo número, mostra o registro e só
  apaga com confirmação `S`; os seguintes sobem de número.
- **6 - FIM** — encerra com confirmação.

**Os dados vivem só nesta sessão**: ficam na RAM enquanto o
programa roda e se perdem ao encerrar, desligar ou dar `RUN` de
novo. Não há salvar/carregar dados em fita nem impressão nesta
conversão.

Diferenças para o programa da revista: lá o usuário definia até
8 campos (máx. 19 caracteres cada) ao abrir o arquivo, a exibição
era em ordem alfabética pelo primeiro campo, a pesquisa era pelo
conteúdo exato de um campo e havia salvar/carregar em fita e
imprimir. Aqui, para caber com folga nos 16 KB do MC-1000, os
campos são os três fixos acima, a lista sai na ordem de inclusão
e a busca é por trecho do nome.

## ROM A, sem payload

Alvo: **ROM MC-1000A** vigente (`mc1000a-coluna-sem-usr.zip`,
CRC32 `65ca141c`). Este programa é só texto e **não usa nenhum
comando exclusivo da ROM A** — só BASIC original (`TEXT`, `HOME`,
`INVERSE`, `INPUT`, `MID$` etc.); testado também na ROM original
(menu, inclusão e lista). Nenhuma função que necessite de payload
de fita é usada: nada de `CLEAR2` (logo, nada de variáveis
inteiras `AB%`/`AB!`) nem de `COLUMN 80`/`32`. O programa roda só
com a ROM e a própria fita.

## Como carregar (MAME4droid)

1. Copie `organize-colecoes-mc1000.wav` para a pasta
   `MAME4droid/roms` do celular, com esse nome exato (sem sufixo
   `(1)`), ao lado do `mc1000.zip` da ROM A (banner
   `MC-1000A CCE COLOR COMPUTER` / `14618 BYTES`).
2. Inicie o MC-1000 vazio até o prompt `OK` do BASIC.
3. Menu do MAME (**START+COIN**, com a máquina rodando) →
   **File Manager → Cassette** → selecione o `.wav`.
4. **Tape Control → Rewind**.
5. No BASIC, digite **`LOAD COLEC`** e aperte RETURN.
   A tela fica parada esperando a fita — é o esperado.
6. Menu do MAME → **Tape Control → Play**. Aguarde voltar o `OK`
   (listras na tela durante a carga são normais; são ~48 s
   de fita em velocidade normal).
7. **`LIST`** para ver o programa, **`RUN`** para usar.

Se repetir “REBOBINE A FITA E / REAPERTE O BOTAO PLAY”, confira o
nome digitado (`LOAD COLEC`), rebobine e dê Play de novo.
O `.cas` é a imagem lógica do mesmo bloco, para outros
emuladores; no MAME4droid usa-se o `.wav`.

## Arquivos

- `organize-colecoes.bas` — fonte BASIC em texto (linhas numeradas).
- `organize-colecoes-mc1000.wav` / `.cas` — fita do programa
  (nome `COLEC`), gerada com
  `../../ferramentas/bas2tape.py organize-colecoes.bas --name COLEC --out organize-colecoes-mc1000`.
- `preview.png` — lista com dois registros, da VRAM emulada.
- `README.md` — este arquivo.

## Testes e limites

Testado em emulador Z80 com a ROM A vigente: menu, inclusão de
2 registros (MOEDA DE 1889 e SELO OLHO DE BOI), lista paginada,
busca por trecho com achado (`OLHO` → 1) e sem achado, modificação
de campo (OBS/VALOR de VALE 50 para VALE 80), apagamento com
confirmação (restou 1 registro) e fim com confirmação, conferindo
telas e a contagem de registros; preview gerado da VRAM emulada.
A fita gerada foi carregada de volta no EMU1000 com a ROM A
(`LOAD COLEC` → `OK`, `RUN` → menu). Programa tokenizado:
3948 bytes.

Isso **não prova** a carga da fita no MAME4droid do Marcelo nem
as cores exatas — esse teste é no aparelho. Se algo parecer
errado, uma foto da tela ajuda a diagnosticar.

Limitações: máximo de 50 registros com os três campos fixos
acima; dados só na sessão (sem salvar em fita); sem impressão;
lista na ordem de inclusão, sem ordenação alfabética; a busca é
sequencial e, com o arquivo cheio de nomes longos, pode levar
alguns segundos (a tela mostra “PROCURANDO...”).
