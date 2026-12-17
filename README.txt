================================================================================
  DEJAVU FORENSICS 2.0
  Forensic file recovery by structure + SVM + neural networks (MLP)

  Developed by Islan Amorim Bezerra
  University of Pernambuco - Polytechnic School of Pernambuco
  Graduate Program in Computer Engineering
  MIT License (see LICENSE.txt)
================================================================================

Recovers files from formatted disk images (dd dump) in 50 EXTENSIONS:

  16 initial ..... JPEG PNG PUB TIFF ACCDB SQL MSG EML ONE JEX PPT/PPTX ODP
                   XLS/XLSX ODS DOC/DOCX ODT
  34 from catalog  PDF PS GIF BMP WEBP HEIC | WAV AVI MP4 MOV M4A MKV WEBM MP3
                   GZ XZ 7Z RAR ZIP | SQLITE PCAP PCAPNG EXE LNK ISO
                   EPUB APK JAR | HTML KML XML RTF VCF ICS

and can LEARN new extensions from examples.

(Em portugues: LEIA-ME.txt)


1) INSTALL ON KALI LINUX - ONE COMMAND
      bash dejavu_forensics_2.1.0.run
   Installs everything, creates the "Dejavu Forensics 2.0" icon on the desktop
   and in the menu, tests and opens the program. (If you downloaded the .zip:
   extract it and run  bash INSTALAR.sh  inside the folder.) Needs internet
   only the first time.
   Remove:  bash ~/dejavu.2.0/DESINSTALAR.sh
   Language: the installer asks (Portugues or English); later, switch with the
   language button of the window, or in the terminal with  dejavu --lang pt|en


2) USE
   From the icon, or:  dejavu-gui
   USER mode ........ choose the .dd image and the output folder ->
                      Recover files (Automatic recovery sets the rest;
                      Advanced options shows each setting)
   DEVELOPER mode ... everything in User + settings, audit and the
                      "Teach a new format" tab (Create folder, Open folder,
                      Refresh, Start training, Open reports)
   From the terminal:
      dejavu carve image.dd -o output
      dejavu carve image.dd -o output --footer sequential   (certainty seal)
         recovers less than the default mode (on the 8 GB image, 14,573
         against 14,789), but gives a seal: with 10 or more, 99.8% were
         identical; below 2, 14%. Use it to know what to trust.
      dejavu class-counterclass confirm --folder output    (SVM and MLP)
   Every command and option also has a Portuguese name (audit = auditar,
   --footer sequential = --rodape sequencial); dejavu --help lists everything.


3) HOW IT DECIDES
   Start .... format signature, checked against the rest of the header; SQL
              and EML, by content.
   End ...... by the format structure (sizes, indexes, markers). In formats
              that do not store their own size, by content, by the sector
              slack or by sequential segmentation.
   Class .... by structure. The SVM and the MLP, trained class x counter-class
              for the 50 extensions, confirm it (optional: a second opinion
              for the report; they discard nothing).


4) WHAT WAS MEASURED
   8 GB image, real files (FAT32, 14,804 known files):
      14,789 identical (99.90%), precision 99.95%, 3 min 31 s
   50,000-file dataset (1,000 of each extension; 13.7 GB FAT32 image):
      49,980 identical (99.96%); 44 extensions at 100%;
      6 files with a wrong end; 7 to 11 min (version 2.1.0, 2026-12-17)
   Real files of the 34 catalog extensions (33 of them; only MKV had none):
      first measurement, tool unchanged, 5,080 files it had never
      seen:  4,837 identical (95.22%), precision 97.50%
         PhotoRec on the same image: 3,353 (66.00%), precision 68.99%
         below 80%: RTF 62.0  PS 71.4  RAR 75.0
      after correction (not blind): 5,048 (99.37%), precision 99.78%
      second disk, 2,215 unseen files of 8 extensions (EXE GIF GZ HTML
      JAR PDF XML ZIP): 2,204 (99.50%), precision 99.86%; PhotoRec 1,306
   The corrected version keeps the numbers of the two images above.
   "Identical" = same SHA-256 as the original.

   Class x counter-class, files left out of training, 50 extensions:
      MLP: F1 >= 80% in header and footer in 50 of 50
      SVM: the same in 44 of 50 (below in footer: GZ PNG XZ HEIC PCAPNG WEBP)
   Class x class (1,225 pairs): mean accuracy in header 99.1% (MLP) and
      99.6% (SVM); in footer 95.4% and 96.8%. Details in resultados_50/.

   Other tools, same machine, one at a time (50,000-file dataset; identical
   files; in parentheses, only the extensions each one declares):
      Dejavu 2.0 ...... 49,978   99.96%            9 min 37 s     7 false
      Dejavu 2.1.0 .... 49,980   99.96%            6 min 53 s     6 false (Dec 17)
      PhotoRec 7.2 .... 38,760   77.52% (80.75%)   4 min 59 s   8,720 false
      Foremost 1.5.7 .. 14,961   29.92% (57.23%)   6 min 29 s  19,917 false
      RecoverJPEG .....    992   JPEG only (99.20%) 2 min 32 s     36 false
      Sleuth Kit ...... 50,000  100%   14 min 40 s  (reads the FAT32 directory
                        entries left over from formatting: it is not carving)
   In PhotoRec, another 5,145 came out whole with extra bytes (87.81% in all).
   For JPEG on the 8 GB image, RecoverJPEG was better (1,002 x 1,001).
   Full tables: resultados_50/comparacao_ferramentas.xlsx

   LIMITATIONS, read before using it in a forensic report:
   - The examples of the 34 catalog extensions (training and the 50,000-file
     dataset) were GENERATED by programs, not collected from real use.
   - The engine fixes were made looking at the measured images. The blind
     number on real files is the first measurement (95.22%); the second disk
     does not confirm RTF, PS, PCAP, PCAPNG, MP3 and MOV.
   - The 2 extra files of version 2.1.0 (a PS followed by an XML and an
     encrypted ACCDB) also came from studying the files missing from the
     50,000-file dataset. The 20 still missing have data after the official
     end of the format, or were truncated or corrupted at the source: from
     the content alone, without the file system, there is no way to know
     where they end.
   - These images have contiguous files: a fragmented file only comes out
     with the reassembly option, and not always.
   - In the balanced binary problem the classifier does well; with the 50
     classes together, compressed formats (XZ, 7Z, ZIP) get confused. That is
     why the structure has the final say.


5) DEMONSTRATION
      cd ~/dejavu.2.0
      dejavu carve imagem_dd/imagemdd_50_extensoes.dd -o rec_demo
      dejavu audit rec_demo --base auditoria/imagemdd_50_extensoes
   150 files generated for testing, 3 of each of the 50 extensions, on a
   formatted FAT32 disk. Measured: 149 of 150 identical; the one that does not
   match is an odd-sized TIFF, which comes out with 1 extra byte (known limit).


6) HOW THE 34 EXTENSIONS WERE TRAINED
   1000 examples per extension (ffmpeg, ImageMagick, LibreOffice, mingw-w64,
   rar, 7z, xorriso and Python; no personal data). Reproducible:
   ferramentas/gerar_exemplos_catalogo.py. 2/3 to learn, 1/3 only to measure.
   Approval rule, automatic: recovery >= 80% AND F1 of the MLP class x
   counter-class >= 80% in header and footer.
   Result: 34 of 34 approved (relatorios_extensoes/catalogo_*.txt).


7) ADDING ONE MORE EXTENSION
   Window: Developer mode -> "Teach a new format" tab.  Or in the terminal:
      put 1000 files in extensoes_novas/<ext>/
      bash ADICIONAR_EXTENSAO.sh <ext>
   If it passes 80%, it joins the program in this folder by itself
   (50 become 51). Step by step with pictures (real example with .mid), in
   Portuguese, in the folder
      PASSO A PASSO PARA CRIAR UMA NOVA EXTENSÃO


8) PRUNING OF THE INPUT NEURONS (thesis experiment; messages in Portuguese)
      bash PODA_RODAR.sh             results + recovery with the pruned
                                     footer network (32 of the 266 inputs)
      bash PODA_RODAR.sh rapido      redoes the experiment on a sample
   Details: resultados_poda/RELATORIO_PODA.txt. Experiment run with the slack
   of the last cluster zeroed.


ABOUT THE DATA IN THIS PACKAGE
   The thesis's own dataset (16,000 files) contains real e-mails and
   documents and does NOT come with this package. Only the trained models and
   the cluster ATTRIBUTES (byte histogram + 10 measures) come with it: they
   are enough to train the networks, and the content cannot be rebuilt from
   them. The demonstration images contain only files generated for testing.


FORENSIC USE: always work on a COPY (dd image) of the device, never on the
original. See the warning in LICENSE.txt.

Dejavu Forensics 2.0 - developed by Islan Amorim Bezerra
Contact: iab@ecomp.poli.br  |  smll@ecomp.poli.br
================================================================================
