# Gera arquivos .one (OneNote) SINTETICOS pelo OneNote de mesa (automacao COM).
# Nenhum dado pessoal: texto sorteado de um vocabulario tecnico fixo e imagens
# geradas aqui. Cada secao do bloco de anotacoes local vira um arquivo .one.
#   powershell -File gerar_one.ps1 [-Out <pasta_amostras>] [-N 20] [-Bloco <pasta_nova>]
param([string]$Out = "$PSScriptRoot\amostras", [int]$N = 20,
      [string]$Bloco = (Join-Path $env:TEMP 'dejavu_one_bloco'))
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
$pal = ("analise recuperacao forense cluster particao imagem disco arquivo assinatura cabecalho " +
        "rodape estrutura rede neural histograma classe amostra teste medicao resultado tabela " +
        "relatorio extensao pericia evidencia integridade hash setor bloco dados metodo laudo " +
        "dispositivo memoria registro sistema acesso pacote protocolo servidor sessao evento").Split(' ')
$rnd = New-Object System.Random 2026
function Frase { $k = $rnd.Next(5, 16); $s = (1..$k | ForEach-Object { $pal[$rnd.Next($pal.Count)] }) -join ' '; $s.Substring(0,1).ToUpper() + $s.Substring(1) + '.' }
function Cor { [System.Drawing.Color]::FromArgb($rnd.Next(256), $rnd.Next(256), $rnd.Next(256)) }
function Imagem {
  $w = $rnd.Next(160, 900); $h = $rnd.Next(120, 700)
  $bmp = New-Object System.Drawing.Bitmap $w, $h
  $g = [System.Drawing.Graphics]::FromImage($bmp); $g.Clear((Cor))
  for ($k = 0; $k -lt $rnd.Next(5, 60); $k++) {
    $b = New-Object System.Drawing.SolidBrush (Cor)
    $x = $rnd.Next($w); $y = $rnd.Next($h); $a = $rnd.Next(5, [int]($w / 2)); $c = $rnd.Next(5, [int]($h / 2))
    if ($rnd.Next(2)) { $g.FillEllipse($b, $x, $y, $a, $c) } else { $g.FillRectangle($b, $x, $y, $a, $c) }
    $b.Dispose()
  }
  $ms = New-Object System.IO.MemoryStream
  if ($rnd.Next(2)) { $bmp.Save($ms, [System.Drawing.Imaging.ImageFormat]::Png); $fmt = 'png' }
  else { $bmp.Save($ms, [System.Drawing.Imaging.ImageFormat]::Jpeg); $fmt = 'jpg' }
  $g.Dispose(); $bmp.Dispose()
  "<one:OE><one:Image format=`"$fmt`"><one:Data>$([Convert]::ToBase64String($ms.ToArray()))</one:Data></one:Image></one:OE>"
}

if (Test-Path $Bloco) { throw "a pasta $Bloco ja existe; apague-a ou escolha outra" }
New-Item -ItemType Directory -Force "$Out\ONE" | Out-Null
$on = New-Object -ComObject OneNote.Application
$nb = ''; $on.OpenHierarchy($Bloco, '', [ref]$nb, 1)        # 1 = cria bloco de anotacoes
$ns = 'http://schemas.microsoft.com/office/onenote/2013/onenote'
for ($i = 1; $i -le $N; $i++) {
  $sec = ''; $on.OpenHierarchy("one_$i.one", $nb, [ref]$sec, 3)   # 3 = cria secao
  for ($p = 0; $p -lt $rnd.Next(1, 7); $p++) {
    $pg = ''; $on.CreateNewPage($sec, [ref]$pg, 0)
    $oes = (1..$rnd.Next(3, 40) | ForEach-Object { "<one:OE><one:T><![CDATA[$(Frase)]]></one:T></one:OE>" }) -join ''
    if ($rnd.Next(10) -lt 4) { $oes += (1..$rnd.Next(1, 4) | ForEach-Object { Imagem }) -join '' }
    $xml = "<?xml version=`"1.0`"?><one:Page xmlns:one=`"$ns`" ID=`"$pg`"><one:Title><one:OE><one:T><![CDATA[$(Frase)]]></one:T></one:OE></one:Title>" +
           "<one:Outline><one:OEChildren>$oes</one:OEChildren></one:Outline></one:Page>"
    $on.UpdatePageContent($xml)
  }
}
$on.SyncHierarchy($nb)
$on.CloseNotebook($nb)
[System.Runtime.InteropServices.Marshal]::ReleaseComObject($on) | Out-Null
Start-Sleep -Seconds 3
Get-ChildItem $Bloco -Filter 'one_*.one' | Copy-Item -Destination "$Out\ONE\"
"one ok: $((Get-ChildItem "$Out\ONE" -Filter *.one).Count) arquivos"
