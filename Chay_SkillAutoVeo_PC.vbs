Set WshShell = CreateObject("WScript.Shell")
Set FSO = CreateObject("Scripting.FileSystemObject")
appDir = FSO.GetParentFolderName(WScript.ScriptFullName)
WshShell.CurrentDirectory = appDir

localAppData = WshShell.ExpandEnvironmentStrings("%LOCALAPPDATA%")
py312 = localAppData & "\Programs\Python\Python312\python.exe"
py311 = localAppData & "\Programs\Python\Python311\python.exe"

If FSO.FileExists(py312) Then
    pyExe = py312
ElseIf FSO.FileExists(py311) Then
    pyExe = py311
Else
    pyExe = "python"
End If

' Chay ngam server.py (khong hien cua so CMD den) va tu dong bat cua so Desktop App (1420x900)
cmd = """" & pyExe & """ -u """ & appDir & "\server.py"" --port 8456"
WshShell.Run cmd, 0, False
