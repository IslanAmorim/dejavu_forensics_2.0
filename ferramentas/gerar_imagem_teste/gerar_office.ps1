# Gera DOC/DOCX, XLS/XLSX, PPT/PPTX, PUB e ACCDB SINTETICOS pelo Office do Windows.
# Nenhum dado pessoal: texto sorteado de um vocabulario tecnico fixo.
#   powershell -File gerar_office.ps1 <pasta_saida> [N]
param([string]$Out = "$PSScriptRoot\amostras", [int]$N = 20, [string]$So = 'DOC,XLS,PPT,PUB,ACCDB')
$lista = $So.Split(',')
$ErrorActionPreference = 'Stop'
$pal = ("analise recuperacao forense cluster particao imagem disco arquivo assinatura cabecalho " +
        "rodape estrutura rede neural histograma classe amostra teste medicao resultado tabela " +
        "relatorio extensao pericia evidencia integridade hash setor bloco dados metodo laudo " +
        "dispositivo memoria registro sistema acesso pacote protocolo servidor sessao evento").Split(' ')
$rnd = New-Object System.Random 2026
function Frase { $k = $rnd.Next(5, 16); $s = (1..$k | ForEach-Object { $pal[$rnd.Next($pal.Count)] }) -join ' '; $s.Substring(0,1).ToUpper() + $s.Substring(1) + '.' }
function SetAutor($props) {
  foreach ($k in 'Author', 'Last Author') {
    $it = [System.__ComObject].InvokeMember('Item', 'GetProperty', $null, $props, @($k))
    [System.__ComObject].InvokeMember('Value', 'SetProperty', $null, $it, @('Dejavu Forensics')) | Out-Null
  }
}
function Texto([int]$k) { (1..$k | ForEach-Object { Frase }) -join "`r`n" }
foreach ($d in 'DOC','XLS','PPT','PUB','ACCDB') { New-Item -ItemType Directory -Force "$Out\$d" | Out-Null }

if ($lista -contains 'DOC') {
$w = New-Object -ComObject Word.Application; $w.Visible = $false; $w.DisplayAlerts = 0
for ($i = 1; $i -le $N; $i++) {
  $doc = $w.Documents.Add(); $doc.Content.Text = Texto ($rnd.Next(5, 400))
  SetAutor $doc.BuiltInDocumentProperties; $doc.RemovePersonalInformation = $true
  if ($rnd.Next(3) -eq 0) { $t = $doc.Tables.Add($doc.Paragraphs.Last.Range, 6, 4); $t.Cell(1,1).Range.Text = 'hash' }
  if ($i % 2) { $doc.SaveAs2("$Out\DOC\doc_$i.doc", 0) } else { $doc.SaveAs2("$Out\DOC\doc_$i.docx", 16) }
  $doc.Close(0)
}
$w.Quit() }

if ($lista -contains 'XLS') {
$x = New-Object -ComObject Excel.Application; $x.Visible = $false; $x.DisplayAlerts = $false
for ($i = 1; $i -le $N; $i++) {
  $wb = $x.Workbooks.Add(); $sh = $wb.Worksheets.Item(1)
  $lin = $rnd.Next(5, 1500)
  $arr = New-Object 'object[,]' $lin, 5
  for ($r = 0; $r -lt $lin; $r++) { $arr[$r,0] = $pal[$rnd.Next($pal.Count)]; for ($c = 1; $c -lt 5; $c++) { $arr[$r,$c] = $rnd.Next(0, 99999) } }
  $sh.Range($sh.Cells(1,1), $sh.Cells($lin,5)).Value2 = $arr
  SetAutor $wb.BuiltinDocumentProperties; $wb.RemovePersonalInformation = $true
  if ($i % 2) { $wb.SaveAs("$Out\XLS\xls_$i.xls", 56) } else { $wb.SaveAs("$Out\XLS\xls_$i.xlsx", 51) }
  $wb.Close($false)
}
$x.Quit() }

if ($lista -contains 'PPT') {
$p = New-Object -ComObject PowerPoint.Application
for ($i = 1; $i -le $N; $i++) {
  $pr = $p.Presentations.Add(0)
  for ($s = 1; $s -le $rnd.Next(1, 12); $s++) {
    $sl = $pr.Slides.Add($s, 2); $sl.Shapes.Item(1).TextFrame.TextRange.Text = Frase; $sl.Shapes.Item(2).TextFrame.TextRange.Text = Texto ($rnd.Next(2, 8))
  }
  SetAutor $pr.BuiltInDocumentProperties; $pr.RemovePersonalInformation = $true
  if ($i % 2) { $pr.SaveAs("$Out\PPT\ppt_$i.ppt", 1) } else { $pr.SaveAs("$Out\PPT\ppt_$i.pptx", 24) }
  $pr.Close()
}
$p.Quit() }

if ($lista -contains 'PUB') {
$pub = New-Object -ComObject Publisher.Application
for ($i = 1; $i -le $N; $i++) {
  $d = $pub.NewDocument()
  $pg = $d.Pages.Item(1)
  for ($k = 0; $k -lt $rnd.Next(1, 6); $k++) {
    $b = $pg.Shapes.AddTextbox(1, 50 + 20*$k, 40 + 60*$k, 400, 50); $b.TextFrame.TextRange.Text = Texto ($rnd.Next(1, 6))
  }
  $d.SaveAs("$Out\PUB\pub_$i.pub"); $d.Close()
}
$pub.Quit() }

if ($lista -contains 'ACCDB') {
for ($i = 1; $i -le $N; $i++) {
  $f = "$Out\ACCDB\accdb_$i.accdb"; if (Test-Path $f) { Remove-Item $f }
  $cat = New-Object -ComObject ADOX.Catalog
  $cs = "Provider=Microsoft.ACE.OLEDB.16.0;Data Source=$f"
  $cat.Create($cs) | Out-Null; $cat.ActiveConnection.Close()
  $cn = New-Object -ComObject ADODB.Connection; $cn.Open($cs)
  $cn.Execute('CREATE TABLE evidencia (id INTEGER, nome TEXT(60), hash TEXT(64), tamanho INTEGER)') | Out-Null
  for ($r = 0; $r -lt $rnd.Next(5, 600); $r++) {
    $h = -join (1..64 | ForEach-Object { '0123456789abcdef'[$rnd.Next(16)] })
    $cn.Execute("INSERT INTO evidencia VALUES ($r, '$($pal[$rnd.Next($pal.Count)])_$r', '$h', $($rnd.Next(1, 9999999)))") | Out-Null
  }
  $cn.Close()
} }
"office ok"
