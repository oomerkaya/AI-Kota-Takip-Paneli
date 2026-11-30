' AI Kota Paneli baslatici: sunucu calismiyorsa konsolsuz baslatir, sonra paneli acar.
' /sessiz : Windows acilisinda kullanilir. Tarayici acilmaz, sunucu arka planda baslar.
Option Explicit
Const URL = "http://127.0.0.1:8765/"
Dim fso, sh, base, i, state, pyw, sessiz, bekleme, arg
Set fso = CreateObject("Scripting.FileSystemObject")
Set sh = CreateObject("WScript.Shell")
base = fso.GetParentFolderName(WScript.ScriptFullName)

sessiz = False
For Each arg In WScript.Arguments
  If LCase(arg) = "/sessiz" Then sessiz = True
Next
' Acilista disk ve CPU mesgul oldugu icin Python gec kalkabilir: sessiz modda 60 sn bekle.
If sessiz Then bekleme = 120 Else bekleme = 20

' 0 = portta kimse yok, 1 = bu panel calisiyor, 2 = portu baska bir uygulama kullaniyor
Function Probe()
  On Error Resume Next
  Dim http
  Set http = CreateObject("MSXML2.ServerXMLHTTP.6.0")
  http.setTimeouts 1000, 1000, 1000, 1000
  http.open "GET", URL & "api/health", False
  http.send
  If Err.Number <> 0 Then
    Probe = 0
  ElseIf http.status = 200 And InStr(http.responseText, """app"":""ai-kota-paneli""") > 0 Then
    Probe = 1
  Else
    Probe = 2
  End If
  Err.Clear
End Function

state = Probe()
If state = 2 Then
  MsgBox "8765 portunu baska bir uygulama kullaniyor. Paneli acmak icin o uygulamayi kapat.", 48, "AI Kota Paneli"
  WScript.Quit 1
End If

If state = 0 Then
  pyw = base & "\.venv\Scripts\pythonw.exe"
  If Not fso.FileExists(pyw) Then
    MsgBox "Sanal ortam bulunamadi. Once kurulum.ps1 dosyasini calistir.", 16, "AI Kota Paneli"
    WScript.Quit 1
  End If
  sh.CurrentDirectory = base
  sh.Run """" & pyw & """ -m app.main", 0, False
  For i = 1 To bekleme
    WScript.Sleep 500
    If Probe() = 1 Then Exit For
  Next
  If Probe() <> 1 Then
    MsgBox "Panel baslatilamadi. Ayrintilar: " & base & "\data\panel.log", 16, "AI Kota Paneli"
    WScript.Quit 1
  End If
End If
If Not sessiz Then sh.Run URL
