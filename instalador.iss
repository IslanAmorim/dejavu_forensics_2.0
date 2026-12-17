; ---------------------------------------------------------------------
; Instalador do Dejavu Forensics 2.0 -- Inno Setup
;
; Gera um unico DejavuForensics2-Setup.exe com TUDO dentro: o programa,
; o interpretador, as bibliotecas numericas e as redes ja treinadas.
; O usuario final nao instala Python nem biblioteca nenhuma.
;
; Compilar:
;     "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" instalador.iss
;
; Pre-requisito: rodar antes o PyInstaller em modo pasta, de forma que
; exista dist\DejavuForensics2\DejavuForensics2.exe.
; ---------------------------------------------------------------------

#define MeuApp        "Dejavu Forensics 2.0"
#define MinhaVersao   "2.1.0"
#define MeuAutor      "Islan Amorim Bezerra"
#define MinhaOrg      "Universidade de Pernambuco - Escola Politecnica"
#define MeuExe        "DejavuForensics2.exe"

[Setup]
AppId={{8F3A1C7E-4B2D-4E9A-9C15-DEJAVU2FORENS}
AppName={#MeuApp}
AppVersion={#MinhaVersao}
AppVerName={#MeuApp}
AppPublisher={#MeuAutor}
AppPublisherURL=mailto:iab@ecomp.poli.br
AppSupportURL=mailto:smll@ecomp.poli.br
AppCopyright={#MinhaOrg}
DefaultDirName={autopf}\DejavuForensics2
DefaultGroupName={#MeuApp}
DisableProgramGroupPage=yes
LicenseFile=LICENSE.txt
OutputDir=instalador
OutputBaseFilename=DejavuForensics2-Setup
SetupIconFile=dejavu.ico
UninstallDisplayIcon={app}\{#MeuExe}
UninstallDisplayName={#MeuApp}

; Compressao maxima: o pacote tem ~300 MB de bibliotecas numericas.
; O compilador do Inno e de 32 bits e nao da conta do dicionario de 64 MB
; do ultra64 -- aborta com "Out of memory". LZMAUseSeparateProcess delega a
; compressao ao islzma64.exe, que roda em 64 bits e nao tem esse teto.
Compression=lzma2/ultra64
SolidCompression=yes
LZMAUseSeparateProcess=yes
LZMANumBlockThreads=4

WizardStyle=modern
PrivilegesRequired=admin
ArchitecturesInstallIn64BitMode=x64compatible
ArchitecturesAllowed=x64compatible

[Languages]
Name: "brazilianportuguese"; \
    MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; \
    GroupDescription: "{cm:AdditionalIcons}"

[Files]
; Programa e todas as dependencias embutidas pelo PyInstaller.
Source: "dist\DejavuForensics2\{#MeuExe}"; DestDir: "{app}"; \
    Flags: ignoreversion
Source: "dist\DejavuForensics2\_internal\*"; DestDir: "{app}\_internal"; \
    Flags: ignoreversion recursesubdirs createallsubdirs

; Redes ja treinadas. Ficam FORA do executavel, ao lado dele, para poderem
; ser retreinadas e substituidas sem gerar o instalador de novo.
Source: "modelos\*"; DestDir: "{app}\modelos"; \
    Flags: ignoreversion recursesubdirs createallsubdirs

; Rotulos da base autoral, usados na auditoria do modo Pesquisa.
Source: "dados\rotulos.csv"; DestDir: "{app}\dados"; \
    Flags: ignoreversion skipifsourcedoesntexist

Source: "README.md"; DestDir: "{app}"; Flags: ignoreversion isreadme
Source: "README.pt-BR.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "RESULTADOS.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "RESULTS.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "dejavu.ico"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#MeuApp}"; Filename: "{app}\{#MeuExe}"; \
    IconFilename: "{app}\dejavu.ico"
; Atalho que ja abre como administrador -- necessario para periciar
; pendrive ou HD cru, que exige leitura de dispositivo fisico.
Name: "{group}\{#MeuApp} (administrador)"; Filename: "{app}\{#MeuExe}"; \
    IconFilename: "{app}\dejavu.ico"; Comment: "Executar como administrador"
Name: "{group}\Documentation (English)"; Filename: "{app}\README.md"
Name: "{group}\Documentacao (Portugues)"; Filename: "{app}\README.pt-BR.md"
Name: "{group}\Resultados medidos"; Filename: "{app}\RESULTADOS.md"
Name: "{group}\{cm:UninstallProgram,{#MeuApp}}"; \
    Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MeuApp}"; Filename: "{app}\{#MeuExe}"; \
    IconFilename: "{app}\dejavu.ico"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MeuExe}"; \
    Description: "{cm:LaunchProgram,{#StringChange(MeuApp, '&', '&&')}}"; \
    Flags: nowait postinstall skipifsilent

[UninstallDelete]
; O PyInstaller e o Python deixam cache que nao consta na lista de
; arquivos; sem isto a pasta sobra apos desinstalar.
Type: filesandordirs; Name: "{app}\_internal"
Type: filesandordirs; Name: "{app}\modelos"
Type: filesandordirs; Name: "{app}\dados"
