"""Traducao inglesa das mensagens, indexada pelo texto em portugues.

A chave e o texto exato que esta dentro de _("...") ou N_("...") no codigo;
os campos {nome} precisam ser os mesmos dos dois lados. O
testes/teste_idioma.py confere as duas coisas. Ver dejavu_forensics/idioma.py.
"""

# flake8: noqa: E501
EN = {
    # --- janela: grupos de tipos -------------------------------------------
    "Documentos": "Documents",
    "Imagens": "Images",
    "Áudio e vídeo": "Audio and video",
    "Compactados e programas": "Archives and programs",
    "E-mail e contatos": "E-mail and contacts",
    "Dados, web e sistema": "Data, web and system",
    "Outros formatos": "Other formats",

    # --- janela: ajuda ------------------------------------------------------
    "O que o Dejavu faz": "What Dejavu does",
    "O Dejavu procura arquivos dentro de uma imagem de disco, ou de um pendrive/HD, lendo o conteúdo de cada bloco, sem usar o sistema de arquivos. Por isso encontra arquivos apagados e até arquivos de discos formatados. Esse método se chama file carving.":
        "Dejavu looks for files inside a disk image, or a USB drive/hard disk, by reading the content of each block, without using the file system. That is why it finds deleted files, and even files from formatted disks. This method is called file carving.",
    "Os quatro passos": "The four steps",
    "1. O que analisar: uma imagem .dd/.img (cópia bit a bit do disco) ou um dispositivo. O Dejavu só lê a origem; nada é alterado.\n2. Que tipos: deixe marcados os formatos que interessam. Menos tipos terminam mais rápido.\n3. Onde salvar: uma pasta vazia, de preferência em outro disco.\n4. Recuperar: o andamento aparece na barra. No fim, o resultado mostra quantos arquivos saíram e de que tipos.":
        "1. What to analyze: a .dd/.img image (a bit-for-bit copy of the disk) or a device. Dejavu only reads the source; nothing is changed.\n2. Which types: keep checked the formats you need. Fewer types finish faster.\n3. Where to save: an empty folder, preferably on another disk.\n4. Recover: the bar shows the progress. At the end, the result shows how many files came out and of which types.",
    "O que fica na pasta de saída": "What goes into the output folder",
    "Uma pasta por tipo (PDF, JPEG...), com os arquivos renomeados pelo próprio SHA-256: o nome é a prova de integridade.\n_Duplicados: mesmo conteúdo de outro arquivo já recuperado.\n_Suspeitos: não fecham na própria estrutura (podem estar incompletos).\n_Fragmentados: remontados a partir de dois pedaços.\n_Sem_Cabecalho: achados pela rede neural, sem a assinatura do início.\nrelatorio.txt: o resumo da recuperação.":
        "One folder per type (PDF, JPEG...), with each file renamed to its own SHA-256: the name is the proof of integrity. The special folders keep their Portuguese names:\n_Duplicados (duplicates): same content as another file already recovered.\n_Suspeitos (suspicious): they do not close in their own structure (they may be incomplete).\n_Fragmentados (fragmented): rebuilt from two pieces.\n_Sem_Cabecalho (headerless): found by the neural network, without the signature at the start.\nrelatorio.txt: the recovery report.",
    "Conferir com os originais": "Check against the originals",
    "Se você tem os arquivos originais, clique em “Conferir com os originais” depois de recuperar. O Dejavu calcula o SHA-256 de cada original e de cada arquivo recuperado e conta quantos originais saíram idênticos, byte a byte.":
        "If you have the original files, click “Check against the originals” after recovering. Dejavu computes the SHA-256 of each original and of each recovered file and counts how many originals came out identical, byte for byte.",
    "Teste rápido": "Quick test",
    "Clique em “Usar a demonstração” no passo 1 (quando o programa traz a imagem de teste) e depois em Recuperar arquivos. Em seguida, em “Conferir com os originais”, a pasta dos originais já vem sugerida. Na imagem de 50 formatos (150 arquivos), o esperado é 149 de 150 idênticos: o único diferente é um TIFF de tamanho ímpar, que sai com 1 byte a mais. No disco de exemplo de 8 arquivos, 8 de 8.":
        "Click “Use the demo” in step 1 (when the program ships with the test image) and then Recover files. Next, in “Check against the originals”, the folder with the originals is already suggested. On the 50-format image (150 files), the expected result is 149 of 150 identical: the only different one is a TIFF of odd size, which comes out 1 byte longer. On the 8-file sample disk, 8 of 8.",
    "Opções avançadas": "Advanced options",
    "Ficam escondidas enquanto a “Recuperação automática” estiver marcada: o programa lê no próprio disco o tamanho do cluster e o offset e escolhe o melhor modelo treinado. Para ver cada ajuste com a explicação ao lado, clique em “Opções avançadas”; para mudá-los, desmarque a “Recuperação automática”. Mude à mão só se souber o que está fazendo: um cluster ou offset errado desalinha a leitura e arquivos deixam de ser achados, sem aviso.":
        "They stay hidden while “Automatic recovery” is checked: the program reads the cluster size and the offset from the disk itself and picks the best trained model. To see each setting with its explanation next to it, click “Advanced options”; to change them, uncheck “Automatic recovery”. Change them by hand only if you know what you are doing: a wrong cluster or offset misaligns the reading and files go unfound, without warning.",
    "Modo Desenvolvedor": "Developer mode",
    "Permite conferir com uma base original durante a recuperação (tabela por formato e planilha auditoria.csv), sempre remonta fragmentados e resgata sem cabeçalho e abre a aba “Ensinar um formato novo”.":
        "Lets you check against an original dataset during the recovery (table per format and the auditoria.csv spreadsheet), always rebuilds fragmented files and rescues headerless ones, and opens the “Teach a new format” tab.",
    "Linha de comando": "Command line",
    "Tudo isto também funciona no terminal: veja dejavu-forensics --help (ou dejavu --help, na instalação pelo .run).":
        "All of this also works in the terminal: see dejavu-forensics --help (or dejavu --help, when installed with the .run).",
    "Ajuda": "Help",
    "Fechar": "Close",

    # --- janela: cabecalho, abas e modos ----------------------------------
    "Recuperar arquivos": "Recover files",
    "Ensinar um formato novo": "Teach a new format",
    "Sobre": "About",
    "Recupera arquivos apagados de imagens de disco e de dispositivos, sem depender do sistema de arquivos.":
        "Recovers deleted files from disk images and devices, without relying on the file system.",
    "Desenvolvido por {autor}": "Developed by {autor}",
    "Modo:": "Mode:",
    "Usuário": "User",
    "Desenvolvedor": "Developer",
    "Os quatro passos, com os ajustes automáticos. Para quem quer recuperar arquivos.":
        "The four steps, with automatic settings. For anyone who wants to recover files.",
    "Mostra a conferência com uma base original durante a recuperação e a aba para ensinar formatos novos. Remonta fragmentados e resgata sem cabeçalho sempre.":
        "Shows the check against an original dataset during the recovery and the tab to teach new formats. Always rebuilds fragmented files and rescues headerless ones.",

    # --- janela: os quatro passos -----------------------------------------
    "O que analisar": "What to analyze",
    "Escolha uma imagem de disco (.dd, .img, .raw ou .001: uma cópia bit a bit do disco) ou um pendrive/HD ligado ao computador. O Dejavu só lê: nada é alterado na origem.":
        "Choose a disk image (.dd, .img, .raw or .001: a bit-for-bit copy of the disk) or a USB drive/hard disk connected to the computer. Dejavu only reads: nothing is changed in the source.",
    "Imagem de disco…": "Disk image…",
    "Pendrive / HD…": "USB drive / disk…",
    "Lê o dispositivo direto. Exige rodar o programa como administrador (root).":
        "Reads the device directly. Requires running the program as administrator (root).",
    "Primeira vez? Teste com a imagem de demonstração que vem com o programa.":
        "First time? Try the demo image that comes with the program.",
    "Usar a demonstração": "Use the demo",
    "Que tipos de arquivo recuperar": "Which file types to recover",
    "Todos vêm marcados. Desmarque o que não interessa: menos tipos terminam mais rápido.":
        "All of them start checked. Uncheck what you do not need: fewer types finish faster.",
    "todos": "all",
    "nenhum": "none",
    "Marcar todos": "Check all",
    "Desmarcar todos": "Uncheck all",
    "{n} de {t} tipos marcados": "{n} of {t} types checked",
    "Onde salvar": "Where to save",
    "Escolha uma pasta vazia, de preferência em outro disco. Nunca salve no disco que está sendo analisado: isso apagaria justamente o que se quer recuperar.":
        "Choose an empty folder, preferably on another disk. Never save to the disk being analyzed: that would overwrite exactly what you want to recover.",
    "Escolher pasta…": "Choose folder…",
    "Base original para conferir durante a recuperação (opcional):":
        "Original dataset to check against during the recovery (optional):",
    "Leva de segundos a horas, conforme o tamanho da origem. O andamento aparece na barra.":
        "It takes from seconds to hours, depending on the size of the source. The bar shows the progress.",
    "Pronto para começar.": "Ready to start.",

    # --- janela: opcoes avancadas -----------------------------------------
    "Opções avançadas (para especialistas)": "Advanced options (for specialists)",
    "Recuperação automática (recomendado)": "Automatic recovery (recommended)",
    "Deixe marcada: o programa lê o disco e escolhe sozinho os ajustes técnicos. Desmarque só se quiser ajustar à mão.":
        "Keep it checked: the program reads the disk and chooses the technical settings by itself. Uncheck it only if you want to set them by hand.",
    "Com a “Recuperação automática” marcada, o programa lê no setor de boot do disco o tamanho do cluster e o offset (reconhece NTFS, FAT16 e FAT32), escolhe o modelo treinado com a melhor acurácia (entre parênteses, a acurácia média na validação cruzada) e usa o rodapé “estrutura”. Esses ajustes ficam travados; para mudá-los, desmarque a caixa. As etapas extras ficam livres nos dois casos.":
        "With “Automatic recovery” checked, the program reads the cluster size and the offset from the disk's boot sector (recognizes NTFS, FAT16 and FAT32), picks the trained model with the best accuracy (in parentheses, the mean cross-validation accuracy) and uses the “estrutura” (structure) footer. These settings stay locked; to change them, uncheck the box. The extra steps stay unlocked either way.",
    "Escolha automática: {x}": "Automatic choice: {x}",
    "Ajuste manual: mude os ajustes abaixo. Para voltar ao automático, marque de novo a “Recuperação automática”.":
        "Manual settings: change the settings below. To go back to automatic, check “Automatic recovery” again.",
    "sem modelo treinado: só estrutura": "no trained model: structure only",
    "geometria não reconhecida: usando o padrão": "geometry not recognized: using the default",
    "Como o tipo de cada arquivo é reconhecido": "How the type of each file is recognized",
    "Modelo:": "Model:",
    "Dá o tipo provável quando a assinatura não basta: um contêiner OLE2 pode ser DOC, XLS, PPT, MSG ou PUB; um ZIP pode ser documento do Office ou do LibreOffice; um texto pode ser SQL ou EML. mlp: rede neural (padrão). svm: os SVM do Dejavu 1.0, classe × contraclasse sobre o histograma. Depois, a estrutura interna do arquivo dá a palavra final quando consegue.":
        "Gives the likely type when the signature is not enough: an OLE2 container can be DOC, XLS, PPT, MSG or PUB; a ZIP can be an Office or LibreOffice document; a text can be SQL or EML. mlp: neural network (default). svm: the SVMs of Dejavu 1.0, class × counter-class on the histogram. Afterwards, the internal structure of the file has the final word whenever it can.",
    "Extração (-fex):": "Features (-fex):",
    "O que a rede mlp lê de cada cluster. ext (padrão, criado nesta tese): o histograma normalizado dos 256 valores de byte mais 10 medidas, como entropia, texto imprimível e sequências de zeros. histo: as 256 contagens cruas, como no Dejavu 1.0. raw: os primeiros 512 bytes do cluster, como no Dejavu 1.0. Só aparecem os modos com modelo treinado.":
        "What the mlp network reads from each cluster. ext (default, created in this thesis): the normalized histogram of the 256 byte values plus 10 measures, such as entropy, printable text and runs of zeros. histo: the 256 raw counts, as in Dejavu 1.0. raw: the first 512 bytes of the cluster, as in Dejavu 1.0. Only the modes with a trained model are listed.",
    "Sem machine learning": "No machine learning",
    "Desliga as redes: o tipo sai só da assinatura e da estrutura interna do arquivo. Serve para comparar resultados. Sem modelo treinado, a recuperação automática liga esta opção sozinha.":
        "Turns the networks off: the type comes only from the signature and the internal structure of the file. Useful to compare results. Without a trained model, automatic recovery turns this on by itself.",
    "Onde termina o arquivo, quando o formato não diz": "Where the file ends, when the format does not say",
    "Rodapé:": "Footer:",
    "Vale para o ACCDB e os formatos de texto, como SQL e EML; nos outros, a própria estrutura do formato diz onde o arquivo acaba.\nestrutura (padrão): para no próximo cabeçalho ou numa sequência longa de clusters zerados; no ACCDB, também quando as páginas do Access acabam.\nsequencial: escolhe o corte olhando a sequência inteira de uma vez e grava um selo de certeza (<pasta>_certeza.csv).\nml: consulta a rede de rodapé a cada cluster, como o Dejavu 1.0; mantido para comparação.\nevidencia: corta onde a probabilidade da classe muda ao longo da sequência.\nnenhum: o arquivo segue até o próximo cabeçalho (o -nofooter do Dejavu 1.0).":
        "Applies to ACCDB and to text formats such as SQL and EML; in the others, the structure of the format itself says where the file ends.\nestrutura (structure, default): stops at the next header or at a long run of zeroed clusters; in ACCDB, also when the Access pages end.\nsequencial (sequential): picks the cut looking at the whole sequence at once and writes a certainty seal (<folder>_certeza.csv).\nml: asks the footer network at every cluster, as in Dejavu 1.0; kept for comparison.\nevidencia (evidence): cuts where the probability of the class changes along the sequence.\nnenhum (none): the file runs until the next header (the -nofooter of Dejavu 1.0).",
    "Etapas extras, depois da varredura": "Extra steps, after the scan",
    "Resgatar sem cabeçalho": "Rescue headerless files",
    "Examina os clusters que não ficaram com nenhum arquivo, classifica cada um pela rede de corpo e junta trechos seguidos do mesmo tipo: são arquivos cujo começo se perdeu. O tipo vem da rede, não de assinatura. Vão para a pasta _Sem_Cabecalho. Precisa do modelo mlp. No modo Desenvolvedor, sempre roda.":
        "Examines the clusters that did not end up in any file, classifies each one with the body network and joins consecutive stretches of the same type: they are files whose beginning was lost. The type comes from the network, not from a signature. They go to the _Sem_Cabecalho folder. Needs the mlp model. In Developer mode, it always runs.",
    "Remontar fragmentados": "Rebuild fragmented files",
    "Para cada arquivo que começa mas fica incompleto (o resto dele está em outro lugar do disco), procura o pedaço que falta logo depois dos arquivos vizinhos que ficaram no meio. Só aceita quando a estrutura do arquivo montado fica completa. Vão para a pasta _Fragmentados. No modo Desenvolvedor, sempre roda.":
        "For each file that starts but is left incomplete (the rest of it is somewhere else on the disk), looks for the missing piece right after the neighboring files that got in the middle. It is accepted only when the structure of the assembled file is complete. They go to the _Fragmentados folder. In Developer mode, it always runs.",
    "Confirmar com SVM e MLP": "Confirm with SVM and MLP",
    "Segunda opinião sobre cada arquivo recuperado: o SVM e a rede MLP, no início e no fim do arquivo, dizem se o conteúdo é mesmo do tipo declarado (classe × contraclasse, de 0 a 4 votos). Não muda a recuperação: grava a planilha <pasta>_confirmacao.csv para o laudo.":
        "A second opinion on each recovered file: the SVM and the MLP network, at the start and at the end of the file, say whether the content really is of the declared type (class × counter-class, 0 to 4 votes). It does not change the recovery: it writes the <folder>_confirmacao.csv spreadsheet for the forensic report.",
    "Geometria do disco": "Disk geometry",
    "Cluster:": "Cluster:",
    "Tamanho do cluster (a unidade de alocação do sistema de arquivos), em bytes. Todo arquivo começa no início de um cluster, e é só nesses pontos que a varredura procura as assinaturas: um valor maior que o real faz arquivos deixarem de ser achados. Padrão: 4096.":
        "Size of the cluster (the allocation unit of the file system), in bytes. Every file starts at the beginning of a cluster, and the scan looks for signatures only at those points: a value larger than the real one makes files go unfound. Default: 4096.",
    "Offset:": "Offset:",
    "Onde começa o primeiro cluster dentro da imagem, em bytes: no NTFS, o início da partição; no FAT, o início da área de dados. O que vem antes não é varrido, e um offset errado desalinha a busca.":
        "Where the first cluster starts inside the image, in bytes: on NTFS, the start of the partition; on FAT, the start of the data area. What comes before it is not scanned, and a wrong offset misaligns the search.",

    # --- janela: escolhas e avisos ----------------------------------------
    "dejavu_demonstracao": "dejavu_demo",
    "Escolha a imagem de disco": "Choose the disk image",
    "Imagens de disco": "Disk images",
    "Todos os arquivos": "All files",
    "Nenhum disco físico encontrado.\n\nNo Windows, a leitura direta de pendrive ou HD exige executar como administrador.":
        "No physical disk found.\n\nOn Windows, reading a USB drive or hard disk directly requires running as administrator.",
    "Escolha o pendrive ou HD": "Choose the USB drive or disk",
    "Escolha o dispositivo a periciar:": "Choose the device to examine:",
    "Sem privilégio de administrador a leitura vai falhar.\nFeche e abra o programa como administrador (root).":
        "Without administrator privileges the reading will fail.\nClose the program and open it again as administrator (root).",
    "Selecionar": "Select",
    "Cancelar": "Cancel",
    "Passo 1: escolha uma imagem de disco válida ou um pendrive/HD.":
        "Step 1: choose a valid disk image or a USB drive/hard disk.",
    "Ler um dispositivo físico exige privilégio de administrador (root).\n\nFeche e abra o programa como administrador.":
        "Reading a physical device requires administrator privileges (root).\n\nClose the program and open it again as administrator.",
    "Passo 3: escolha a pasta onde salvar os arquivos.":
        "Step 3: choose the folder where the files will be saved.",
    "Passo 2: marque ao menos um tipo de arquivo.": "Step 2: check at least one file type.",
    "Cluster e offset precisam ser números inteiros.": "Cluster and offset must be whole numbers.",
    "A pasta de saída já tem arquivos:\n{p}\n\nO Dejavu organiza tudo o que estiver solto nela em pastas por tipo e renomeia pelo SHA-256. O melhor é usar uma pasta vazia.\n\nContinuar mesmo assim?":
        "The output folder already has files:\n{p}\n\nDejavu sorts every loose file in it into folders by type and renames it to its SHA-256. It is best to use an empty folder.\n\nContinue anyway?",

    # --- janela: andamento e registro -------------------------------------
    "Dejavu Forensics 2.0 pronto. Siga os passos de 1 a 4.":
        "Dejavu Forensics 2.0 ready. Follow steps 1 to 4.",
    "Detalhes (registro de tudo o que o programa fez)":
        "Details (log of everything the program did)",
    "Preparando…": "Preparing…",
    "Lendo a origem: {p}  ·  {n} arquivos encontrados": "Reading the source: {p}  ·  {n} files found",
    "Leitura concluída. Terminando…": "Reading finished. Wrapping up…",
    "Remontando arquivos fragmentados…": "Rebuilding fragmented files…",
    "Resgatando arquivos sem cabeçalho…": "Rescuing headerless files…",
    "Conferindo com a base original…": "Checking against the original dataset…",
    "Confirmando cada arquivo com SVM e MLP…": "Confirming each file with SVM and MLP…",
    "Organizando a pasta de saída…": "Organizing the output folder…",
    "Concluído: {n} arquivos recuperados. Veja o resultado acima.":
        "Done: {n} files recovered. See the result above.",
    "Parou com erro. Veja os detalhes embaixo.": "Stopped with an error. See the details below.",
    "Parou com um erro:\n\n{e}": "Stopped with an error:\n\n{e}",
    "ERRO: {tipo}: {msg}": "ERROR: {tipo}: {msg}",
    "SVM não encontrado; seguindo só com a estrutura.":
        "SVM not found; going on with the structure only.",
    "Nenhum modelo treinado encontrado; seguindo só com a estrutura.":
        "No trained model found; going on with the structure only.",
    "Recuperando {n} tipos de {img}\n   atributos {fex}, modelo {mod}, rodapé {rod}\n   cluster {cl}, offset {off}":
        "Recovering {n} types from {img}\n   features {fex}, model {mod}, footer {rod}\n   cluster {cl}, offset {off}",
    "selo de certeza: {s}": "certainty seal: {s}",
    "{n} arquivos recuperados em {t} s ({mb} MB)\n{cl} clusters lidos, {cand} candidatos, {desc} descartados":
        "{n} files recovered in {t} s ({mb} MB)\n{cl} clusters read, {cand} candidates, {desc} discarded",
    "Remontados: {a} de {b} candidatos": "Rebuilt: {a} of {b} candidates",
    "Resgate sem cabeçalho não foi possível: {e}": "Headerless rescue was not possible: {e}",
    "Resgatados sem cabeçalho: {a}, de {b} clusters livres":
        "Rescued without header: {a}, from {b} free clusters",
    "{n} hashes únicos na base original": "{n} unique hashes in the original dataset",

    # --- janela: resultado e conferencia ----------------------------------
    "Resultado": "Result",
    "Arquivos recuperados": "Files recovered",
    "Tipos encontrados": "Types found",
    "Tempo": "Time",
    "Tamanho": "Size",
    "Por tipo:": "By type:",
    "Separados para análise:": "Set aside for analysis:",
    "_Duplicados: mesmo conteúdo de outro já recuperado.\n_Suspeitos: não fecham na própria estrutura.\n_Fragmentados: remontados de dois pedaços.\n_Sem_Cabecalho: achados pela rede, sem assinatura de início.\n_Falso_Positivo: não constam na base original (modo Desenvolvedor).":
        "_Duplicados (duplicates): same content as another file already recovered.\n_Suspeitos (suspicious): they do not close in their own structure.\n_Fragmentados (fragmented): rebuilt from two pieces.\n_Sem_Cabecalho (headerless): found by the network, without the start signature.\n_Falso_Positivo (false positive): not in the original dataset (Developer mode).",
    "Conferência com a base original: {v} de {t} arquivos da base recuperados idênticos.":
        "Check against the original dataset: {v} of {t} dataset files recovered identical.",
    "Abrir pasta de saída": "Open output folder",
    "Abrir relatório": "Open report",
    "Conferir com os originais (SHA-256)…": "Check against the originals (SHA-256)…",
    "Se você tem os arquivos originais, o Dejavu calcula o SHA-256 de cada um e conta quantos foram recuperados idênticos, byte a byte.":
        "If you have the original files, Dejavu computes the SHA-256 of each one and counts how many were recovered identical, byte for byte.",
    "Escolha a pasta com os arquivos originais": "Choose the folder with the original files",
    "Conferindo com os originais…": "Checking against the originals…",
    "Conferência com os originais em {p}: {i} de {t} idênticos.":
        "Check against the originals in {p}: {i} of {t} identical.",
    "não encontrado idêntico: {n}": "no identical copy found: {n}",
    "Conferência concluída.": "Check finished.",
    "A pasta escolhida não tem arquivos para comparar.": "The chosen folder has no files to compare.",
    "{i} de {t} originais foram recuperados idênticos, byte a byte ({p}).":
        "{i} of {t} originals were recovered identical, byte for byte ({p}).",
    "Sem cópia idêntica: {lista}": "No identical copy: {lista}",

    # --- janela: ensinar um formato novo ----------------------------------
    "Ensine o Dejavu a recuperar um formato que ele ainda não conhece. Com os exemplos, ele aprende como o formato começa e termina e treina as redes neurais (MLP). Se passar no teste, o formato entra na lista de tipos, nos dois modos.":
        "Teach Dejavu to recover a format it does not know yet. From the examples, it learns how the format starts and ends and trains the neural networks (MLP). If it passes the test, the format joins the list of types, in both modes.",
    "Nome do formato": "Format name",
    "Digite a extensão, só letras e números (ex.: psd), e clique em Criar pasta.":
        "Type the extension, letters and numbers only (e.g. psd), and click Create folder.",
    "Extensão:": "Extension:",
    "Criar pasta": "Create folder",
    "Exemplos": "Examples",
    "Abra a pasta e copie para ela arquivos do formato. Recomendado: {r} arquivos (mínimo {m}). Depois clique em Atualizar para conferir a contagem.":
        "Open the folder and copy files of the format into it. Recommended: {r} files (minimum {m}). Then click Refresh to check the count.",
    "Abrir pasta": "Open folder",
    "Atualizar": "Refresh",
    "Treinar": "Train",
    "Leva alguns minutos: aprende o início e o fim, treina as redes MLP e mede tudo em 1/3 dos arquivos. O relatório diz se o formato foi aprovado.":
        "It takes a few minutes: it learns the start and the end, trains the MLP networks and measures everything on 1/3 of the files. The report says whether the format was approved.",
    "Iniciar treinamento": "Start training",
    "Abrir relatórios": "Open reports",
    "Digite a extensão, só letras e números (ex.: psd).":
        "Type the extension, letters and numbers only (e.g. psd).",
    "{ext} já é uma das 16 classes iniciais.": "{ext} is already one of the 16 built-in classes.",
    "Pasta criada: {p}": "Folder created: {p}",
    "Cole nela os arquivos (recomendado: {r}) e clique em Atualizar.":
        "Paste the files into it (recommended: {r}) and click Refresh.",
    "Abra manualmente:\n{p}\n\n({e})": "Open it manually:\n{p}\n\n({e})",
    "{n} arquivos na pasta (recomendado {r})": "{n} files in the folder (recommended {r})",
    "A pasta tem {n} arquivos. Coloque ao menos {m} (recomendado {r}) em:\n{p}":
        "The folder has {n} files. Put at least {m} (recommended {r}) in:\n{p}",
    "Treinar o formato {ext} com {n} arquivos?\n\nLeva alguns minutos: aprende o início e o fim, treina as 3 redes MLP e mede tudo em 1/3 dos arquivos.":
        "Train the {ext} format with {n} files?\n\nIt takes a few minutes: it learns the start and the end, trains the 3 MLP networks and measures everything on 1/3 of the files.",
    "treinando…": "training…",
    "Treinamento do formato {ext}": "Training the {ext} format",
    "Não foi possível: {e}": "Not possible: {e}",
    "não concluído (veja os detalhes)": "not finished (see the details)",
    "recuperação {i}/{t}, MLP classe × contraclasse F1 cabeçalho {mh}% / rodapé {mf}% (SVM {sh}% / {sf}%)":
        "recovery {i}/{t}, MLP class × counter-class F1 header {mh}% / footer {mf}% (SVM {sh}% / {sf}%)",
    "{nome} APROVADO: {resumo}": "{nome} APPROVED: {resumo}",
    "{nome} APROVADO e adicionado ao software.\n\n{resumo}\n\nJá aparece no passo 2, “Que tipos de arquivo recuperar”.\n\nRelatório do treinamento:\n{rel}":
        "{nome} APPROVED and added to the software.\n\n{resumo}\n\nIt already shows in step 2, “Which file types to recover”.\n\nTraining report:\n{rel}",
    "{nome} REPROVADO: {resumo}": "{nome} REJECTED: {resumo}",
    "{nome} REPROVADO: não entrou no software.\n\n{motivos}\n\nUse {r} arquivos e treine de novo.\n\nRelatório do treinamento:\n{rel}":
        "{nome} REJECTED: it was not added to the software.\n\n{motivos}\n\nUse {r} files and train again.\n\nTraining report:\n{rel}",

    # --- janela: sobre ------------------------------------------------------
    "Versão {v}": "Version {v}",
    "O Dejavu Forensics recupera 50 formatos de arquivo de imagens de disco (dd) e de dispositivos, mesmo depois de apagados ou de o disco ser formatado, sem depender do sistema de arquivos. Ele acha cada arquivo pela assinatura, lê a estrutura interna do formato para saber onde o arquivo termina e usa redes neurais (MLP) e SVM como segunda opinião.":
        "Dejavu Forensics recovers 50 file formats from disk images (dd) and devices, even after they are deleted or the disk is formatted, without relying on the file system. It finds each file by its signature, reads the internal structure of the format to know where the file ends, and uses neural networks (MLP) and SVM as a second opinion.",
    "Só conta como recuperado o arquivo idêntico ao original, byte a byte, conferido pelo SHA-256.":
        "A file only counts as recovered when it is identical to the original, byte for byte, as checked by SHA-256.",
    "Pesquisa de doutorado na Universidade de Pernambuco (UPE). A versão 1.0, para JPEG e PNG, veio do mestrado.":
        "Doctoral research at the University of Pernambuco (UPE), Brazil. Version 1.0, for JPEG and PNG, came from the master's research.",
    "Autor": "Author",
    "Contato": "Contact",
    "Licença": "License",
    "Código e downloads": "Code and downloads",

    # --- linha de comando: audit.py ------------------------------------------
    "arquivos gravados ....... {total}": "files saved ............. {total}",
    "estruturalmente integros  {validos} ({validos2:.2f}%)":
        "structurally intact       {validos} ({validos2:.2f}%)",
    "verdadeiros positivos ... {verdadeiros} ({recuperado_pct:.2f}%)":
        "true positives .......... {verdadeiros} ({recuperado_pct:.2f}%)",
    "falso-positivos ......... {falsos} ({falso_positivo_pct:.2f}%)":
        "false positives ......... {falsos} ({falso_positivo_pct:.2f}%)",
    "duplicados .............. {duplicados} ({duplicado_pct:.2f}%)":
        "duplicates .............. {duplicados} ({duplicado_pct:.2f}%)",
    "tempo de execucao ....... {h}:{m:02d}:{s:02d}":
        "execution time .......... {h}:{m:02d}:{s:02d}",

    # --- linha de comando: autoteste.py --------------------------------------
    "selecionando amostras: {total}/{classes}": "selecting samples: {total}/{classes}",
    "montando imagem sintetica...": "building synthetic image...",
    "recuperando de {tamanho_img:.1f} MB...": "recovering from {tamanho_img:.1f} MB...",

    # --- linha de comando: carver.py -----------------------------------------
    "   {arquivos} arquivos ({idx}/{total} clusters)":
        "   {arquivos} files ({idx}/{total} clusters)",

    # --- linha de comando: catalogo_treino.py --------------------------------
    "[1-3/6] exemplos, recuperacao pela estrutura (imagem dd + SHA-256) e atributos, extensao por extensao...":
        "[1-3/6] examples, recovery by structure (dd image + SHA-256) and features, extension by extension...",
    "      {n:<7} sem pasta extensoes_novas/{formatos}":
        "      {n:<7} no folder extensoes_novas/{formatos}",
    "      {n:<7} {ok}/{total} confirmados pela estrutura: poucos":
        "      {n:<7} {ok}/{total} confirmed by structure: few",
    "      {n:<7} {ok}/{total} confirmados | {c} aprendem, {te} medem | recuperados {k}/{te} ({estrutura:.1f}%)":
        "      {n:<7} {ok}/{total} confirmed | {c} learn, {te} measure | recovered {k}/{te} ({estrutura:.1f}%)",
    "[4/6] treinando a rede unica: 16 classes + {dados} novas...":
        "[4/6] training the single network: 16 classes + {dados} new...",
    "      rede de {nomes_rede:<9} pronta em {t:.0f} s  (16 classes iniciais: {acc16:.1f}%)":
        "      network for {nomes_rede:<9} ready in {t:.0f} s  (16 initial classes: {acc16:.1f}%)",
    "[5/6] classe x contra-classe (SVM e MLP) e aprovacao (recuperacao e MLP >= {limiar:.0f}%):":
        "[5/6] class x counter-class (SVM and MLP) and approval (recovery and MLP >= {limiar:.0f}%):",
    "      {n:<7} {motivos}  recup {estrutura:5.1f}%  MLP cab {f1:5.1f}% rod {f12:5.1f}%  SVM cab {f13:5.1f}% rod {f14:5.1f}%  rede unica cab {f15:5.1f}% rod {f16:5.1f}%":
        "      {n:<7} {motivos}  recov {estrutura:5.1f}%  MLP hdr {f1:5.1f}% ftr {f12:5.1f}%  SVM hdr {f13:5.1f}% ftr {f14:5.1f}%  single net hdr {f15:5.1f}% ftr {f16:5.1f}%",
    "APROVADA ": "APPROVED ",
    "REPROVADA": "REJECTED ",
    "[6/6] redes finais com {aprovadas} extensoes aprovadas (todos os exemplos)...":
        "[6/6] final networks with {aprovadas} approved extensions (all examples)...",
    "[6/6] nenhuma aprovada; o software continua como estava":
        "[6/6] none approved; software remains unchanged",
    "      relatorio: {relatorio}": "      report: {relatorio}",
    "      rede de {nomes_rede} gravada ({t:.0f} s)":
        "      network for {nomes_rede} saved ({t:.0f} s)",
    "  DEJAVU FORENSICS 2.0 - TREINAMENTO DO CATALOGO DE EXTENSOES":
        "  DEJAVU FORENSICS 2.0 - EXTENSION CATALOG TRAINING",
    "  Desenvolvido por {autor}": "  Developed by {autor}",
    "Data: {time}   tempo: {tempo_min} min   Python {platform} ({platform2}), scikit-learn {version}":
        "Date: {time}   time: {tempo_min} min   Python {platform} ({platform2}), scikit-learn {version}",
    "Regra de aprovacao: recuperacao >= {limiar:.0f}% E F1 da MLP classe x contra-classe >= {limiar:.0f}%":
        "Approval rule: recovery >= {limiar:.0f}% AND MLP class x counter-class F1 >= {limiar:.0f}%",
    "no cabecalho e no rodape.": "in the header and in the footer.",
    "Medidas em 1/3 dos exemplos de cada extensao, que NAO entrou no treino.":
        "Measured on the 1/3 of each extension's examples that was NOT used in training.",
    "Classe x contra-classe: protocolo do mestrado, balanceado, SVM (histograma,":
        "Class x counter-class: master's research protocol, balanced, SVM (histogram,",
    "linear ou polinomial grau 3) e MLP (256-128, 266 atributos); rodape com a":
        "linear or polynomial degree 3) and MLP (256-128, 266 features); footer with the",
    "sobra do cluster como no disco. Rede unica: uma MLP com todas as classes e o":
        "cluster slack as on disk. Single network: one MLP with all classes and the",
    "NEG ao mesmo tempo -- pergunta mais dificil, sai aqui so como informacao.":
        "NEG at the same time -- a harder question, shown here for information only.",
    "{n:<8}{lidos:>10}   sem exemplos validos suficientes":
        "{n:<8}{lidos:>10}   insufficient valid examples",
    "Classes que o software ja tinha, medidas do mesmo jeito:":
        "Classes the software already had, measured the same way:",
    "Aprovadas: {aprovadas} de {rede}  ->  o software passa a reconhecer {aprovadas2} extensoes.":
        "Approved: {aprovadas} of {rede}  ->  the software now recognizes {aprovadas2} extensions.",
    "16 classes iniciais na mesma rede (acuracia): cabecalho {header:.1f}% | rodape {footer:.1f}% | corpo {body:.1f}%":
        "16 initial classes in the same network (accuracy): header {header:.1f}% | footer {footer:.1f}% | body {body:.1f}%",
    "Os exemplos sao arquivos GERADOS para o teste (ffmpeg, ImageMagick,":
        "Examples are GENERATED files for testing (ffmpeg, ImageMagick,",
    "LibreOffice, mingw-w64, rar, 7z, xorriso e Python), sem dado pessoal.":
        "LibreOffice, mingw-w64, rar, 7z, xorriso and Python), no personal data.",
    "Os modelos das 16 classes iniciais (pasta modelos/) nao sao alterados;":
        "The models of the 16 initial classes (modelos/ folder) are not changed;",
    "as redes com as extensoes ficam em modelos/com_extensoes.":
        "the networks with the extensions are in modelos/com_extensoes.",
    "Dejavu Forensics 2.0 - desenvolvido por {autor}":
        "Dejavu Forensics 2.0 - developed by {autor}",

    # --- linha de comando: classe_contraclasse.py ----------------------------
    "      classe x contra-classe: {alvos} extensoes x 2 posicoes x (SVM + MLP)":
        "      class x counter-class: {alvos} extensions x 2 positions x (SVM + MLP)",
    "      {classe:<7} {posicao:<9} SVM ({kernel:<6}) F1 {f1:5.1f}%   MLP F1 {f12:5.1f}%":
        "      {classe:<7} {posicao:<9} SVM ({kernel:<6}) F1 {f1:5.1f}%   MLP F1 {f12:5.1f}%",
    "      banco gravado em {pasta} ({t0:.1f} min)":
        "      model bank saved in {pasta} ({t0:.1f} min)",
    "      pares {k}/{tarefas}": "      pairs {k}/{tarefas}",
    "   {classe:<7} {lst:>6} arquivos   votos medios {soma:.2f} de 4   sem nenhum voto: {soma2}":
        "   {classe:<7} {lst:>6} files   average votes {soma:.2f} of 4   with no votes: {soma2}",

    # --- linha de comando: cli.py --------------------------------------------
    "\n=== CENSO DA BASE ===": "\n=== DATASET CENSUS ===",
    "\namostras: cabecalho {n_head}, rodape {n_foot}, corpo {n_body}":
        "\nsamples: header {n_head}, footer {n_foot}, body {n_body}",
    "gravado em {npz}": "saved in {npz}",
    "\n=== RESUMO ===": "\n=== SUMMARY ===",
    "{parte:<9} acuracia {acuracia_media:6.2f}% (+/- {acuracia_desvio:.2f})  {amostras} amostras":
        "{parte:<9} accuracy {acuracia_media:6.2f}% (+/- {acuracia_desvio:.2f})  {amostras} samples",
    "{parte:<9} treinado com {amostras} amostras": "{parte:<9} trained with {amostras} samples",
    "\n=== CASCATA ===": "\n=== CASCADE ===",
    "camada 2 (MLP) .............. {acuracia_camada2:6.2f}%":
        "layer 2 (MLP) ............... {acuracia_camada2:6.2f}%",
    "camada 3 (Transformer) ...... {acuracia_camada3:6.2f}%   {ms_por_cluster_camada3:.2f} ms/cluster":
        "layer 3 (Transformer) ....... {acuracia_camada3:6.2f}%   {ms_por_cluster_camada3:.2f} ms/cluster",
    "cascata ..................... {acuracia_cascata:6.2f}%   escalando {fracao_escalada:.1f}%":
        "cascade ..................... {acuracia_cascata:6.2f}%   scaling {fracao_escalada:.1f}%",
    "classe": "class",
    "camada2": "layer2",
    "camada3": "layer3",
    "cascata": "cascade",
    "aviso: SVM nao encontrado; seguindo so com a estrutura":
        "warning: SVM not found; proceeding with structure only",
    "erro: a rede {rede_rodape} usa atributos '{mode}', mas --fex e '{fex}'":
        "error: network {rede_rodape} uses features '{mode}', but --fex is '{fex}'",
    "rede de rodape: {rede_rodape} ({entradas} entradas)":
        "footer network: {rede_rodape} ({entradas} inputs)",
    "aviso: nenhum modelo encontrado em {modelos}; seguindo so com a estrutura":
        "warning: no model found in {modelos}; proceeding with structure only",
    "tipos invalidos: {invalidos}\nvalidos: {classes}":
        "invalid types: {invalidos}\nvalid: {classes}",
    "aviso: sem modelos/delimitador.joblib (ou cluster diferente de 4096); usando --rodape estrutura":
        "warning: no modelos/delimitador.joblib (or cluster other than 4096); using --footer structure",
    "selo de certeza: {selos}": "certainty seal: {selos}",
    "\n=== remontagem de arquivos fragmentados ===": "\n=== rebuilding fragmented files ===",
    "{remontados} remontados de {tentados} candidatos ({bytes:.1f} MB)":
        "{remontados} rebuilt from {tentados} candidates ({bytes:.1f} MB)",
    "\n=== resgate de arquivos sem cabecalho ===": "\n=== rescue of headerless files ===",
    "nao foi possivel: {erro}": "not possible: {erro}",
    "{resgatados} resgatados ({bytes:.1f} MB) de {clusters_examinados} clusters livres examinados":
        "{resgatados} rescued ({bytes:.1f} MB) from {clusters_examinados} free clusters examined",
    "\n{arquivos} arquivos recuperados em {tempo_s} s":
        "\n{arquivos} files recovered in {tempo_s} s",
    "{bytes:.1f} MB, {clusters_lidos} clusters lidos, {candidatos} candidatos, {descartados} descartados, {rejeitados_ml} vetados pela rede":
        "{bytes:.1f} MB, {clusters_lidos} clusters read, {candidatos} candidates, {descartados} discarded, {rejeitados_ml} vetoed by the network",
    "{criadas} extensoes no software:": "{criadas} extensions in the software:",
    "  base ({base}): {base2}": "  built-in ({base}): {base2}",
    "  catalogo ({cat}): {cat2}": "  catalog ({cat}): {cat2}",
    "Criadas com nova-extensao: nenhuma. Para criar: coloque exemplos em {pasta_exemplos}{sep}<ext> e rode 'nova-extensao <ext>'.":
        "Created with new-extension: none. To create: place examples in {pasta_exemplos}{sep}<ext> and run 'new-extension <ext>'.",
    "Criadas com nova-extensao ({criadas}):": "Created with new-extension ({criadas}):",
    "  {nome:<8} .{extensao:<6} inicio {assinatura:<24} fim: {d}  [{identicos}/{exemplos} identicos no teste]":
        "  {nome:<8} .{extensao:<6} start {assinatura:<24} end: {d}  [{identicos}/{exemplos} identical in test]",
    "Nao foi possivel: {e}": "Not possible: {e}",
    "{extensao} removida.": "{extensao} removed.",
    "{extensao} nao e uma extensao criada com nova-extensao.":
        "{extensao} is not an extension created with new-extension.",
    "\nNao foi possivel: {e}": "\nNot possible: {e}",
    "EXTENSAO {nome}: {aprovada}  (criterio: >= {limiar})":
        "EXTENSION {nome}: {aprovada}  (criterion: >= {limiar})",
    "APROVADA": "APPROVED",
    "  inicio     : {assinatura}": "  start      : {assinatura}",
    "  fim        : {d}": "  end        : {d}",
    "  recuperacao: {identicos} de {testados} identicos byte a byte ({identicos2}), em exemplos fora do aprendizado":
        "  recovery   : {identicos} of {testados} identical byte for byte ({identicos2}), in examples outside training",
    "  {q:<11}: classe x contra-classe  MLP F1 {f1} | SVM F1 {f12}":
        "  {q:<11}: class x counter-class  MLP F1 {f1} | SVM F1 {f12}",
    "  rede unica : cabecalho F1 {f1} | rodape F1 {f12} | corpo F1 {f13}":
        "  single net : header F1 {f1} | footer F1 {f12} | body F1 {f13}",
    "  16 classes : cabecalho {acuracia_16_classes} | rodape {acuracia_16_classes2} | corpo {acuracia_16_classes3} (continuam reconhecidas)":
        "  16 classes : header {acuracia_16_classes} | footer {acuracia_16_classes2} | body {acuracia_16_classes3} (still recognized)",
    "\n  {nome} JA FAZ PARTE DO SOFTWARE: carve, interface e auditoria a reconhecem sozinhos, com as redes novas.":
        "\n  {nome} IS NOW PART OF THE SOFTWARE: carve, the interface and the audit recognize it on their own, with the new networks.",
    "\n  Nao entrou no software. Motivo: ": "\n  It was not added to the software. Reason: ",
    "  Dica: use {recomendado} exemplos, como cada classe da tese, e rode de novo.":
        "  Tip: use {recomendado} examples, like each class in the thesis, and run again.",
    "\n  Relatorio de treinamento: {relatorio}": "\n  Training report: {relatorio}",
    "fora do catalogo: {invalidas}\ncatalogo: {nomes}":
        "outside catalog: {invalidas}\ncatalog: {nomes}",
    "informe --pasta com os arquivos recuperados": "specify --folder with the recovered files",
    "gravado: {saida}": "saved: {saida}",
    "\nCLASSE x CONTRA-CLASSE: {classes} extensoes ({criado}) - F1 em arquivos fora do treino":
        "\nCLASS x COUNTER-CLASS: {classes} extensions ({criado}) - F1 on files outside training",
    "MLP cab.": "MLP hdr.",
    "MLP rod.": "MLP ftr.",
    "SVM cab.": "SVM hdr.",
    "SVM rod.": "SVM ftr.",
    "Classe": "Class",
    "Na imagem": "In image",
    "Recuperados": "Recovered",
    "Byte a byte": "Identical",
    "TOTAL": "TOTAL",
    "\n{gravados} arquivos gravados de uma imagem de {tamanho_imagem_mb:.1f} MB em {tempo_s} s":
        "\n{gravados} files saved from an image of {tamanho_imagem_mb:.1f} MB in {tempo_s} s",
    "{espurios} nao conferem com nenhum original. Espaco livre: {slack}.":
        "{espurios} do not match any original. Free space: {slack}.",
    "indexando a base original...": "indexing the original dataset...",
    "   {indice} hashes unicos na base": "   {indice} unique hashes in the dataset",
    "\ndetalhamento em {destino}": "\ndetails in {destino}",
    "Dejavu Forensics 2.0 -- recuperacao de {classes} formatos por machine learning":
        "Dejavu Forensics 2.0 -- recovery of {classes} formats by machine learning",
    "idioma das mensagens (padrao: o escolhido na janela ou o do sistema)":
        "message language (default: the one chosen in the window or the system's)",
    "comando": "command",
    "rotula a base e monta o conjunto de treino": "labels the dataset and builds the training set",
    "pasta": "folder",
    "pasta com os arquivos da base autoral": "folder with the authored dataset files",
    "treina as redes de cabecalho, rodape e corpo": "trains the header, footer, and body networks",
    "modo de extracao de atributos (padrao: ext)": "feature extraction mode (default: ext)",
    "mlp = rede neural (padrao); svm = igual ao Dejavu 1.0":
        "mlp = neural network (default); svm = same as Dejavu 1.0",
    "validacao cruzada; 0 desliga": "cross-validation; 0 disables",
    "treina a camada 3 (Transformer de bytes) e mede o ganho da cascata":
        "trains layer 3 (byte Transformer) and measures the cascade gain",
    "confianca da camada 2 abaixo da qual vale acionar a camada 3 (padrao 0.85)":
        "layer 2 confidence below which layer 3 is triggered (default 0.85)",
    "recupera arquivos de uma imagem pericial": "recovers files from a forensic image",
    "imagem": "image",
    "lista separada por virgula, ex: DOC,XLS,JPEG": "comma-separated list, e.g.: DOC,XLS,JPEG",
    "deslocamento da particao dentro da imagem, em bytes":
        "partition offset inside the image, in bytes",
    "confianca minima da rede para aceitar a decisao":
        "minimum network confidence to accept the decision",
    "so estrutura e numero magico, sem rede neural":
        "structure and magic number only, no neural network",
    "como fechar ACCDB, SQL e EML: estrutura (padrao), sequencial (segmentacao da sequencia inteira, com selo de certeza), ml (rede a cada cluster, como o Dejavu 1.0), evidencia (ponto de mudanca da sequencia inteira) ou nenhum (equivale ao -nofooter)":
        "how to close ACCDB, SQL and EML: structure (default), sequential (segmentation of the entire sequence, with certainty seal), ml (network at every cluster, like Dejavu 1.0), evidence (change point of the entire sequence) or none (equivalent to -nofooter)",
    "tenta remontar arquivos fragmentados usando os arquivos vizinhos ja recuperados como pista":
        "attempts to rebuild fragmented files using already recovered neighboring files as clues",
    "procura arquivos sem cabecalho nos clusters livres, pela rede de corpo":
        "searches for headerless files in free clusters, using the body network",
    "confianca minima da rede no resgate (padrao 0.60)":
        "minimum network confidence in rescue (default 0.60)",
    "deixa a rede vetar assinatura ja casada, como faz o Dejavu 1.0 (desligado por padrao; ver README)":
        "lets the network veto an already matched signature, as Dejavu 1.0 does (disabled by default; see README)",
    "arquivo .joblib de uma rede de rodape podada (gerada por 'podar --salvar'); use com --rodape ml":
        ".joblib file of a pruned footer network (generated by 'prune --save'); use with --footer ml",
    "poda das entradas da rede de rodape guiada pelo orcamento de erro":
        "pruning of footer network inputs guided by the error budget",
    "com --salvar, as redes podadas vao para <modelos>/poda":
        "with --save, the pruned networks go to <models>/poda",
    "pasta da base original: mede a recuperacao arquivo por arquivo, cluster a cluster":
        "original dataset folder: measures recovery file by file, cluster by cluster",
    "numeros de entradas testados (padrao 4,8,16,32,64,128)":
        "numbers of inputs tested (default 4,8,16,32,64,128)",
    "300 arquivos por classe, 3 folds, k=8,32": "300 files per class, 3 folds, k=8,32",
    "treina e grava as redes podadas finais": "trains and saves final pruned networks",
    "refaz o relatorio e os graficos a partir do JSON": "rebuilds report and charts from JSON",
    "acrescenta uma extensao aprendendo com exemplos (pasta extensoes_novas/<ext>)":
        "adds an extension learning from examples (folder extensoes_novas/<ext>)",
    "extensao": "extension",
    "ex.: psd": "e.g.: psd",
    "pasta com os exemplos (padrao: extensoes_novas/<ext>)":
        "folder with examples (default: extensoes_novas/<ext>)",
    "bytes do inicio em hex, se os exemplos nao tiverem inicio em comum (ex.: '25 50 44 46')":
        "starting bytes in hex, if examples don't share common start (e.g.: '25 50 44 46')",
    "mostra as extensoes ja acrescentadas": "shows already added extensions",
    "tira a extensao informada": "removes the given extension",
    "treina JUNTAS as extensoes do catalogo que tem exemplos em extensoes_novas/<ext>; entram as que passarem de 80%%":
        "trains TOGETHER the catalog extensions that have examples in extensoes_novas/<ext>; those above 80%% are added",
    "lista separada por virgula (padrao: todo o catalogo)":
        "comma-separated list (default: entire catalog)",
    "SVM e MLP de cada extensao contra a contra-classe":
        "SVM and MLP of each extension against the counter-class",
    "listar os F1; treinar todas; matriz par a par (JPEG x PNG...); confirmar arquivos recuperados":
        "list F1 scores; train all; pairwise matrix (JPEG vs PNG...); confirm recovered files",
    "pasta com arquivos recuperados (confirmar)": "folder with recovered files (confirm)",
    "arquivo de saida (confirmar, matriz)": "output file (confirm, matrix)",
    "mede a ferramenta contra uma resposta conhecida": "measures the tool against a known answer",
    "pasta com a base de arquivos": "folder with the file dataset",
    "conteudo do espaco livre (padrao: aleatorio, como o wipe deixa)":
        "content of the free space (default: random, as a wipe leaves it)",
    "confere a saida contra a base original": "checks the output against the original dataset",
    "saida": "output",
    "pasta da base autoral": "authored dataset folder",
    "tempo do carving, em segundos": "carving time, in seconds",
    "move duplicados e falso-positivos para subpastas":
        "moves duplicates and false positives to subfolders",

    # --- linha de comando: corpus.py -----------------------------------------
    "  {i}/{names} rotulados": "  {i}/{names} labeled",
    "  {i}/{names} processados": "  {i}/{names} processed",
    "rotulos.csv e clusters.npz nao sao da mesma base":
        "rotulos.csv and clusters.npz are not from the same dataset",

    # --- linha de comando: delimitador.py ------------------------------------
    "  {y} clusters, {y2} estados": "  {y} clusters, {y2} states",

    # --- linha de comando: extensoes.py --------------------------------------
    "aviso: {arquivo} ilegivel ({e}); extensoes novas ignoradas":
        "warning: {arquivo} unreadable ({e}); new extensions ignored",
    "aviso: extensao {nome} com definicao invalida ({e})":
        "warning: extension {nome} with invalid definition ({e})",
    "falta dados/atributos_ext.npz (os atributos das 16 classes da tese); sem ele a rede nao pode ser treinada":
        "missing dados/atributos_ext.npz (the 16 thesis classes' features); without it the network cannot be trained",
    "      rede de {nomes:<9} {nome}: F1 {f1:5.1f}%  acerto {acerto:5.1f}%  ({amostras_teste} clusters de teste)   16 classes: {acuracia_16_classes:5.1f}%   [{t0:.0f} s]":
        "      network for {nomes:<9} {nome}: F1 {f1:5.1f}%  accuracy {acerto:5.1f}%  ({amostras_teste} test clusters)   16 classes: {acuracia_16_classes:5.1f}%   [{t0:.0f} s]",
    "      {posicao:<9} SVM ({kernel}) F1 {f1:5.1f}%   MLP F1 {f12:5.1f}%   ({n} clusters de teste)":
        "      {posicao:<9} SVM ({kernel}) F1 {f1:5.1f}%   MLP F1 {f12:5.1f}%   ({n} test clusters)",
    "      rede de {part} gravada": "      network for {part} saved",
    "tamanho gravado no cabecalho (byte {offset}, {formato}-endian{delta})":
        "size recorded in the header (byte {offset}, {formato}-endian{delta})",
    "little": "little",
    "big": "big",
    "marcador '{mostrar}' ({modo} que aparecer)": "marker '{mostrar}' ({modo} occurrence)",
    "sem regra: fecha no proximo cabecalho (aproximado)":
        "no rule: ends at the next header (approximate)",
    "use so letras e numeros na extensao (ex.: psd)":
        "use only letters and numbers in extension (e.g.: psd)",
    "{nome} ja e uma das extensoes do software (veja nova-extensao --listar)":
        "{nome} is already one of the software's extensions (see new-extension --list)",
    "criei a pasta {pasta}: coloque nela {recomendado} ou mais arquivos .{ext} e rode de novo":
        "I created the folder {pasta}: put {recomendado} or more .{ext} files in it and run again",
    "[1/6] {exemplos} exemplos em {pasta}": "[1/6] {exemplos} examples in {pasta}",
    "poucos exemplos ({exemplos}); use {recomendado} arquivos .{ext}, como cada classe da tese":
        "too few examples ({exemplos}); use {recomendado} .{ext} files, like each class in the thesis",
    "      aviso: a tese usa {recomendado} arquivos por classe; com {exemplos} a rede tende a nao passar de {limiar:.0f}%":
        "      warning: the thesis uses {recomendado} files per class; with {exemplos} the network tends not to exceed {limiar:.0f}%",
    "os exemplos nao comecam com bytes em comum; informe a assinatura com --assinatura (ex.: '25 50 44 46')":
        "the examples do not start with common bytes; give the signature with --signature (e.g.: '25 50 44 46')",
    "a assinatura {sig} e a mesma da familia {fam}: esta extensao e um {fam} por dentro (ex.: .epub/.apk sao ZIP, .msi e OLE2). Ela nao se distingue pelo inicio; precisa de regra interna propria e de retreino da rede":
        "the signature {sig} is the same as the {fam} family: this extension is a {fam} inside (e.g.: .epub/.apk are ZIP, .msi is OLE2). It cannot be told apart by its start; it needs its own internal rule and retraining of the network",
    "[2/6] assinatura de inicio: {sig}  ('{mostrar}')":
        "[2/6] start signature: {sig}  ('{mostrar}')",
    "  -- {fora} exemplos fora do padrao, ignorados":
        "  -- {fora} examples outside the pattern, ignored",
    "[3/6] estrutura: testando {hip} regras de fim em {teste} exemplos separados (imagem dd + conferencia byte a byte)":
        "[3/6] structure: testing {hip} end rules on {teste} separate examples (dd image + byte-for-byte check)",
    "      {descrever:<58} {n}/{teste} identicos": "      {descrever:<58} {n}/{teste} identical",
    "[4/6] treinando as redes MLP com a classe {nome} junto com as demais (alguns minutos)...":
        "[4/6] training the MLP networks with class {nome} together with the others (a few minutes)...",
    "      classe x contra-classe (SVM e MLP)...": "      class x counter-class (SVM and MLP)...",
    "cabecalho": "header",
    "rodape": "footer",
    "corpo": "body",
    "recuperacao {p:.0f}%": "recovery {p:.0f}%",
    "recuperacao de teste {taxa_estrutura:.0f}% (precisa >= {limiar:.0f}%)":
        "test recovery {taxa_estrutura:.0f}% (needs >= {limiar:.0f}%)",
    "MLP classe x contra-classe com F1 {f1_min:.0f}% no cabecalho/rodape (precisa >= {limiar:.0f}%)":
        "MLP class x counter-class with F1 {f1_min:.0f}% on header/footer (needs >= {limiar:.0f}%)",
    "[5/6] REPROVADA: ": "[5/6] REJECTED: ",
    "[6/6] nada foi gravado; o software continua como estava":
        "[6/6] nothing was saved; the software is unchanged",
    "[5/6] APROVADA: treinando as redes finais com todos os exemplos...":
        "[5/6] APPROVED: training the final networks with all examples...",
    "[6/6] {nome} adicionada ao software ({arquivo}; redes em {modelos_ext})":
        "[6/6] {nome} added to the software ({arquivo}; networks in {modelos_ext})",
    "      relatorio de treinamento: {relatorio}": "      training report: {relatorio}",
    "  DEJAVU FORENSICS 2.0 - RELATORIO DE TREINAMENTO DE EXTENSAO NOVA":
        "  DEJAVU FORENSICS 2.0 - NEW EXTENSION TRAINING REPORT",
    "  Extensao: {nome} (.{extensao})    Resultado: {aprovada}":
        "  Extension: {nome} (.{extensao})    Result: {aprovada}",
    "Ambiente .......... Python {platform} ({platform2}), scikit-learn {version}, numpy {version2}":
        "Environment ....... Python {platform} ({platform2}), scikit-learn {version}, numpy {version2}",
    "   pasta de exemplos ....... {pasta}": "   examples folder ......... {pasta}",
    "   arquivos lidos .......... {n_exemplos}  (recomendado: {recomendado}, como cada classe da base da tese)":
        "   files read .............. {n_exemplos}  (recommended: {recomendado}, like each class of the thesis dataset)",
    "   com a assinatura ........ {n_validos}  (fora do padrao, ignorados: {fora_do_padrao})":
        "   with signature .......... {n_validos}  (outside pattern, ignored: {fora_do_padrao})",
    "   tamanho (min/med/max) ... {t:,} / {t2:,} / {t3:,} bytes":
        "   size (min/avg/max) ...... {t:,} / {t2:,} / {t3:,} bytes",
    "   divisao ................. {n_treino} para aprender (2/3), {n_teste} so para medir (1/3, nunca vistos no treino)":
        "   split ................... {n_treino} for training (2/3), {n_teste} only for testing (1/3, never seen in training)",
    "2. REGRA DE INICIO (numero magico)": "2. START RULE (magic number)",
    "   assinatura .............. {sig}  ('{mostrar}'), no byte {offset}":
        "   signature ............... {sig}  ('{mostrar}'), at byte {offset}",
    "   aprendida como o prefixo comum aos exemplos; numero de versao no":
        "   learned as the prefix common to the examples; a version number at the",
    "   fim do prefixo e descartado. Conferido contra as assinaturas das":
        "   end of the prefix is discarded. Checked against the signatures of the",
    "   extensoes do software: nao colide com nenhuma familia existente.":
        "   software's extensions: it does not collide with any existing family.",
    "3. REGRA DE FIM - hipoteses testadas numa imagem dd":
        "3. END RULE - hypotheses tested on a dd image",
    "   (exemplos de teste gravados em sequencia, ruido aleatorio entre eles":
        "   (test examples written in sequence, with random noise between them,",
    "    como o wipe deixa; recuperados e conferidos por SHA-256)":
        "    as a wipe leaves it; recovered and checked by SHA-256)",
    "   recuperacao da regra escolhida: {identicos}/{testados} = {identicos2}":
        "   recovery of chosen rule: {identicos}/{testados} = {identicos2}",
    "4. REDES NEURAIS (MLP) - treino com a classe nova junto com as demais":
        "4. NEURAL NETWORKS (MLP) - training with the new class together with the others",
    "   arquitetura ............. MLP {hidden_layer_sizes}, {activation}, {solver}, alpha {alpha}, lote {batch_size}, taxa {learning_rate_init}, ate {max_iter} epocas, parada antecipada ({n_iter_no_change} sem melhora)":
        "   architecture ............ MLP {hidden_layer_sizes}, {activation}, {solver}, alpha {alpha}, batch {batch_size}, rate {learning_rate_init}, up to {max_iter} epochs, early stopping ({n_iter_no_change} no improvement)",
    "   atributos ............... ext: histograma normalizado (256) + 10 medidas = {ext_len} entradas":
        "   features ................ ext: normalized histogram (256) + 10 measures = {ext_len} inputs",
    "   redes ................... cabecalho (inicio de arquivo), rodape (fim), corpo (meio)":
        "   networks ................ header (start of file), footer (end), body (middle)",
    "   16 classes antigas ...... 80% treino / 20% teste (dados/clusters.npz)":
        "   16 old classes .......... 80% train / 20% test (dados/clusters.npz)",
    "   sobreamostragem ......... exemplos da classe nova repetidos {repeticoes}x (equilibra contra ~1000 por classe antiga)":
        "   oversampling ............ new class examples repeated {repeticoes}x (balances against ~1000 per old class)",
    "   outras extensoes ........ {outras_extensoes} (reaprendidas junto)":
        "   other extensions ........ {outras_extensoes} (relearned together)",
    "   clusters de treino ...... cabecalho {head}, rodape {foot}, corpo {body}":
        "   training clusters ....... header {head}, footer {foot}, body {body}",
    "   clusters de teste ....... cabecalho {head}, rodape {foot}, corpo {body}":
        "   test clusters ........... header {head}, footer {foot}, body {body}",
    "   F1 = equilibrio entre achar a classe nova e nao confundir as outras":
        "   F1 = balance between finding the new class and not confusing the others",
    "   com ela. '16 classes' = acuracia das classes antigas na mesma rede.":
        "   with it. '16 classes' = accuracy of the old classes in the same network.",
    "   tempo de treino e avaliacao: {tempo_rede_s} s":
        "   training and evaluation time: {tempo_rede_s} s",
    "4b. CLASSE x CONTRA-CLASSE (protocolo do mestrado, balanceado)":
        "4b. CLASS x COUNTER-CLASS (master's research protocol, balanced)",
    "   contra-classe: as outras extensoes do software em partes iguais;":
        "   counter-class: the software's other extensions in equal parts;",
    "   arquivos de teste fora do treino; sobra do cluster como no disco.":
        "   test files outside the training; cluster slack as on disk.",
    "5. CRITERIO DE APROVACAO": "5. APPROVAL CRITERION",
    "   recuperacao de teste >= {pct}  E  F1 da MLP classe x contra-classe >= {pct} no cabecalho e no rodape":
        "   test recovery >= {pct}  AND  MLP class x counter-class F1 >= {pct} on header and footer",
    "   DECISAO: APROVADA - a extensao entrou no software.":
        "   DECISION: APPROVED - the extension was added to the software.",
    "     redes finais ..... {modelos_ext}": "     final networks ... {modelos_ext}",
    "     (treinadas de novo com TODOS os exemplos; carve, interface e":
        "     (retrained with ALL examples; carve, the interface and the",
    "      auditoria passam a usa-las sozinhos)": "      audit use them on their own)",
    "   DECISAO: REPROVADA - nada foi gravado; o software continua igual.":
        "   DECISION: REJECTED - nothing was saved; the software remains unchanged.",
    "     sugestao: use {recomendado} exemplos e treine de novo.":
        "     suggestion: use {recomendado} examples and train again.",
    "   Os modelos das 16 classes iniciais (pasta modelos/) nao sao alterados.":
        "   The models of the 16 initial classes (modelos/ folder) are not changed.",
    "   A extensao e reconhecida em dois niveis, como na tese: a ESTRUTURA":
        "   The extension is recognized at two levels, as in the thesis: the STRUCTURE",
    "   (inicio e fim) delimita o arquivo byte a byte; a REDE reconhece a":
        "   (start and end) delimits the file byte for byte; the NETWORK recognizes the",
    "   classe pelo conteudo do cluster - o que permite confirmar o tipo e":
        "   class by cluster content - which allows confirming the type and",
    "   resgatar arquivo cujo cabecalho foi destruido. A aprovacao exige os":
        "   rescuing a file whose header was destroyed. Approval requires both,",
    "   dois, medidos em exemplos que nao participaram do aprendizado.":
        "   measured on examples that did not participate in training.",
    "{nome} e uma das 50 extensoes do software; so sai extensao criada com nova-extensao":
        "{nome} is one of the software's 50 extensions; only an extension created with new-extension can be removed",
    "redes das 50 extensoes restauradas": "networks of the 50 extensions restored",
    "refazendo as redes sem a extensao removida (alguns minutos)...":
        "rebuilding networks without the removed extension (a few minutes)...",

    # --- linha de comando: organizar.py --------------------------------------
    "organizando {i}/{nomes}": "organizing {i}/{nomes}",
    "DEJAVU FORENSICS 2.0 - relatorio de recuperacao": "DEJAVU FORENSICS 2.0 - recovery report",
    "tempo de execucao ... {tempo_s}:{tempo_s2:02d}":
        "execution time ...... {tempo_s}:{tempo_s2:02d}",
    "ARQUIVOS RECUPERADOS POR CLASSE": "RECOVERED FILES BY CLASS",
    "SEPARADOS PARA ANALISE": "SEPARATED FOR ANALYSIS",
    "  {duplicados:<18} {duplicados2:>7}   ({duplicados3:.2f}%)  mesmo SHA-256":
        "  {duplicados:<18} {duplicados2:>7}   ({duplicados3:.2f}%)  same SHA-256",
    "  {suspeitos:<18} {suspeitos2:>7}   ({suspeitos3:.2f}%)  nao fecha na propria estrutura":
        "  {suspeitos:<18} {suspeitos2:>7}   ({suspeitos3:.2f}%)  does not close in its own structure",
    "  {fragmentados:<18} {fragmentados2:>7}   remontados de dois pedacos":
        "  {fragmentados:<18} {fragmentados2:>7}   rebuilt from two pieces",
    "  {sem_cabecalho:<18} {sem_cabecalho2:>7}   achados pela rede, sem assinatura":
        "  {sem_cabecalho:<18} {sem_cabecalho2:>7}   found by the network, without a signature",
    "  {falso_positivo:<18} {falso_positivo2:>7}   ({falso_positivo3:.2f}%)  nao consta na base":
        "  {falso_positivo:<18} {falso_positivo2:>7}   ({falso_positivo3:.2f}%)  not in the dataset",
    "CONFERENCIA CONTRA A BASE ORIGINAL": "CHECK AGAINST ORIGINAL DATASET",
    "  arquivos na base ..... {na_base}": "  files in dataset ..... {na_base}",
    "  conferem byte a byte . {verdadeiros} ({cobertura:.2f}% da base)":
        "  match byte for byte .. {verdadeiros} ({cobertura:.2f}% of the dataset)",
    "Sem base original, nao e possivel apontar falso-positivo:":
        "Without the original dataset, false positives cannot be pointed out:",
    "um arquivo pode ser valido e ainda assim nao pertencer ao":
        "a file can be valid and still not belong to the",
    "conjunto procurado. O que se pode afirmar sozinho e que os":
        "set being searched for. What can be stated on its own is that the",
    "arquivos em {suspeitos} nao fecham na propria estrutura.":
        "files in {suspeitos} do not close in their own structure.",
    "total gravado ......... {total} arquivos, {bytes:.1f} MB":
        "total saved ........... {total} files, {bytes:.1f} MB",
    "Os arquivos foram renomeados com o proprio SHA-256: o nome e a":
        "The files were renamed with their own SHA-256: the name is the",
    "prova de integridade, e nao ha como haver colisao de nome.":
        "proof of integrity, and there cannot be a name collision.",

    # --- linha de comando: poda.py -------------------------------------------
    "      {criterio}: restam {ativos} entradas": "      {criterio}: {ativos} inputs remain",
    "      varridos {feito}/{arqs} arquivos": "      scanned {feito}/{arqs} files",
    "rotulos.csv nao corresponde aos dados de treino; refaca o comando 'base'":
        "rotulos.csv does not match the training data; run the 'dataset' command again",
    "pasta da base nao encontrada: {base}": "dataset folder not found: {base}",
    "[poda] {f} arquivos; atributos {mode}": "[pruning] {f} files; features {mode}",
    "\n[fold {fo}/{folds}] {tr} arquivos de treino, {te} de teste":
        "\n[fold {fo}/{folds}] {tr} training files, {te} test files",
    "   poda gulosa, criterio '{cr}'...": "   greedy pruning, criterion '{cr}'...",
    "   retreino {cr} k={k}...": "   retraining {cr} k={k}...",
    "   varrendo os arquivos de teste cluster a cluster...":
        "   scanning test files cluster by cluster...",
    "   fold {fo} em {t_fold:.0f} s": "   fold {fo} in {t_fold:.0f} s",
    "\n[poda] concluido em {tempo_s:.0f} s -> {caminho}":
        "\n[pruning] completed in {tempo_s:.0f} s -> {caminho}",
    "\n[finais] poda gulosa '{cr}' em todos os arquivos...":
        "\n[final] greedy pruning '{cr}' on all files...",
    "   gravado {nome}": "   saved {nome}",

    # --- linha de comando: resgate.py ----------------------------------------
    "   remontado {cls} em {start}: {dados} bytes, {trechos} fragmentos":
        "   rebuilt {cls} at {start}: {dados} bytes, {trechos} fragments",
    "sem modelo de corpo treinado": "no trained body model",
    "   {resgatados} resgatados (cluster {a})": "   {resgatados} rescued (cluster {a})",

    # --- linha de comando: svm16.py ------------------------------------------
    "  {classe:<6} {posicao:<7} {kernel:<11} acc {acuracia:5.2f}%  f1 {f1:5.2f}%":
        "  {classe:<6} {posicao:<7} {kernel:<11} acc {acuracia:5.2f}%  f1 {f1:5.2f}%",
    "  {classe:<6} reaproveitado do mestrado": "  {classe:<6} reused from master's research",

    # --- linha de comando: train.py ------------------------------------------
    "estimador desconhecido: {kind}": "unknown estimator: {kind}",
    "      fold {k}/{folds}: acuracia {accs:.2f}%": "      fold {k}/{folds}: accuracy {accs:.2f}%",
    "\n[{part}] montando atributos ({mode})...": "\n[{part}] building features ({mode})...",
    "   {x} amostras, {shape} atributos, {set} classes":
        "   {x} samples, {shape} features, {set} classes",
    "   validacao cruzada {folds}-fold ({kind})...": "   cross-validation {folds}-fold ({kind})...",
    "   >> acuracia {acuracia_media:.2f}% (+/- {acuracia_desvio:.2f})":
        "   >> accuracy {acuracia_media:.2f}% (+/- {acuracia_desvio:.2f})",
    "   treino final ({kind})...": "   final training ({kind})...",
    "PyTorch nao esta instalado": "PyTorch is not installed",
    "[{part}] {tr} treino, {te} teste, {set} classes":
        "[{part}] {tr} train, {te} test, {set} classes",
    "   camada 2 (MLP sobre histograma)...": "   layer 2 (MLP over histogram)...",
    "   camada 2: {acc2:.2f}%  ({t0:.0f}s)": "   layer 2: {acc2:.2f}%  ({t0:.0f}s)",
    "   camada 3 (Transformer de bytes), {epocas} epocas...":
        "   layer 3 (byte Transformer), {epocas} epochs...",
    "   camada 3: {acc3:.2f}%  ({ms_por_cluster:.2f} ms/cluster)":
        "   layer 3: {acc3:.2f}%  ({ms_por_cluster:.2f} ms/cluster)",
    "   cascata : {accc:.2f}%  escalando {fracao:.1f}% dos clusters":
        "   cascade : {accc:.2f}%  scaling {fracao:.1f}% of clusters",

    # --- linha de comando: transformer.py ------------------------------------
    "      epoca {ep}/{epocas}: perda {soma:.4f}  validacao {acc:.2f}%  ({t0:.0f}s)":
        "      epoch {ep}/{epocas}: loss {soma:.4f}  validation {acc:.2f}%  ({t0:.0f}s)",

    # --- linha de comando: extensoes.py --------------------------------------
    ", ajuste {d}": ", adjustment {d}",
    "primeiro": "first",
    "ultimo": "last",
}
