# Runs the game (Krondor.exe, or dosbox.exe directly when the launcher is not built yet) from game/ in a window
# for a few seconds, takes screenshots, optionally sends keys and clicks, closes it and prints the DOSBox log.
# Usage: powershell -File tools/run_test.ps1 [-Seconds 20] [-Shots "5 10"] [-Actions "8:click 300 200;9:key Space"]
#        [-GameDir dist\Betrayal-at-Krondor-Revived] [-Set "shader=crt-auto"] [-Direct]
# Actions: "<sec>:click <x> <y>" (client coordinates), "<sec>:key <VK name or letter>", "<sec>:close".
# click and key move the real mouse and keyboard: do not use them while someone works at the PC.
param([int]$Seconds = 20, [string]$Shots = "", [string]$Actions = "", [string]$GameDir = "", [string]$Set = "",
      [switch]$Direct)

$root = Split-Path -Parent $PSScriptRoot
$game = if ($GameDir) { (Resolve-Path $GameDir).Path } else { Join-Path $root "game" }
$out = Join-Path $root "logs"
New-Item -ItemType Directory -Force $out | Out-Null
Add-Type -AssemblyName System.Drawing, System.Windows.Forms
Add-Type @"
using System;
using System.Runtime.InteropServices;
public static class W {
    [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
    [DllImport("user32.dll")] public static extern bool GetClientRect(IntPtr h, out RECT r);
    [DllImport("user32.dll")] public static extern bool ClientToScreen(IntPtr h, ref POINT p);
    [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
    [DllImport("user32.dll")] public static extern bool PostMessage(IntPtr h, uint m, IntPtr w, IntPtr l);
    [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
    [DllImport("user32.dll")] public static extern void mouse_event(uint f, int x, int y, uint d, IntPtr e);
    [DllImport("user32.dll")] public static extern void keybd_event(byte vk, byte scan, uint f, IntPtr e);
    [DllImport("user32.dll")] public static extern uint MapVirtualKey(uint code, uint type);
    [DllImport("user32.dll")] public static extern bool SetProcessDpiAwarenessContext(IntPtr c);
    [DllImport("user32.dll")] public static extern bool PrintWindow(IntPtr h, IntPtr dc, uint flags);
    [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr h);
    [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
    [DllImport("user32.dll")] public static extern int GetWindowText(IntPtr h, System.Text.StringBuilder s, int n);
    public delegate bool CB(IntPtr h, IntPtr l);
    [DllImport("user32.dll")] public static extern bool EnumWindows(CB cb, IntPtr l);
    public static System.Collections.Generic.List<IntPtr> Visible(uint pid) {
        var o = new System.Collections.Generic.List<IntPtr>();
        EnumWindows((h, l) => { uint p; GetWindowThreadProcessId(h, out p); if (p == pid && IsWindowVisible(h)) o.Add(h); return true; }, IntPtr.Zero);
        return o;
    }
    [StructLayout(LayoutKind.Sequential)] public struct RECT { public int L, T, R, B; }
    [StructLayout(LayoutKind.Sequential)] public struct POINT { public int X, Y; }
}
"@
[W]::SetProcessDpiAwarenessContext([IntPtr]-4) | Out-Null

$events = @()
foreach ($t in ($Shots -split "[, ]+" | Where-Object { $_ })) { $events += [pscustomobject]@{ At = [double]$t; Kind = "shot"; Arg = "" } }
foreach ($a in ($Actions -split ";" | Where-Object { $_.Trim() })) {
    $at, $rest = $a.Trim() -split ":", 2
    $kind, $arg = $rest.Trim() -split " ", 2
    $events += [pscustomobject]@{ At = [double]$at; Kind = $kind; Arg = $arg }
}
$events = $events | Sort-Object At

$t0 = Get-Date
$log = Join-Path $out "dosbox.log"
$launcher = Join-Path $game "Krondor.exe"
$extra = @("--set", "fullscreen=off") + (($Set -split ";" | Where-Object { $_ }) | ForEach-Object { "--set", $_ })
if ((Test-Path $launcher) -and -not $Direct) {
    $p = Start-Process -FilePath $launcher -ArgumentList ((@("--log", $log) + $extra) | ForEach-Object { "`"$_`"" }) -WorkingDirectory $game -PassThru
    Start-Sleep -Milliseconds 1500
    $p = Get-Process dosbox -ErrorAction SilentlyContinue | Where-Object { $_.Path -like "$game*" } | Select-Object -First 1
} else {
    $dosbox = Join-Path $game "dosbox"
    $p = Start-Process -FilePath (Join-Path $dosbox "dosbox.exe") -ArgumentList $extra -WorkingDirectory $dosbox `
        -RedirectStandardOutput $log -RedirectStandardError "$log.err" -PassThru
}
if (-not $p) { Write-Output "game process not found"; exit 1 }
try { $p.WaitForInputIdle(5000) | Out-Null } catch { Start-Sleep -Seconds 1 }
function Set-Front($hwnd) {
    # an Alt tap lets this process move the foreground (Windows foreground lock)
    [W]::keybd_event(0x12, 0x38, 0, [IntPtr]::Zero); [W]::keybd_event(0x12, 0x38, 2, [IntPtr]::Zero)
    [W]::SetForegroundWindow($hwnd) | Out-Null
    Start-Sleep -Milliseconds 100
}
function Wait-Until($sec) {
    $left = $sec * 1000 - ((Get-Date) - $t0).TotalMilliseconds
    if ($left -gt 0) { Start-Sleep -Milliseconds ([int]$left) }
}
foreach ($e in $events) {
    Wait-Until $e.At
    if ($p.HasExited) { break }
    $p.Refresh(); $h = $p.MainWindowHandle
    switch ($e.Kind) {
        "shot" {
            # every visible window of the game (main window, dialogs), captured even when covered
            foreach ($wh in [W]::Visible([uint32]$p.Id)) {
                $r = New-Object W+RECT; [W]::GetWindowRect($wh, [ref]$r) | Out-Null
                $w = [Math]::Max(1, $r.R - $r.L); $hh = [Math]::Max(1, $r.B - $r.T)
                $t = New-Object System.Text.StringBuilder 64; [W]::GetWindowText($wh, $t, 64) | Out-Null
                $bmp = New-Object System.Drawing.Bitmap $w, $hh
                $g = [System.Drawing.Graphics]::FromImage($bmp)
                $dc = $g.GetHdc(); [W]::PrintWindow($wh, $dc, 2) | Out-Null; $g.ReleaseHdc($dc)
                $name = ($t.ToString() -replace '[^A-Za-z0-9]', '')
                $file = Join-Path $out ("shot_{0}_{1}.png" -f $e.At, $name)
                $bmp.Save($file); $g.Dispose(); $bmp.Dispose()
                Write-Output "screenshot $file (${w}x$hh at $($r.L),$($r.T))"
            }
        }
        "click" {
            $x, $y = $e.Arg -split " "
            $pt = New-Object W+POINT; $pt.X = [int]$x; $pt.Y = [int]$y
            [W]::ClientToScreen($h, [ref]$pt) | Out-Null
            Set-Front $h
            [W]::SetCursorPos($pt.X, $pt.Y) | Out-Null
            Start-Sleep -Milliseconds 80
            [W]::mouse_event(2, 0, 0, 0, [IntPtr]::Zero); Start-Sleep -Milliseconds 60; [W]::mouse_event(4, 0, 0, 0, [IntPtr]::Zero)
            Write-Output "click $x,$y"
        }
        "key" {
            # a key or a combination such as ctrl+F6 (modifiers: ctrl, alt, shift)
            Set-Front $h
            $vks = foreach ($k in ($e.Arg -split "\+")) {
                switch ($k.ToLower()) { "ctrl" { 0x11 } "alt" { 0x12 } "shift" { 0x10 }
                    default { if ($k.Length -eq 1) { [byte][char]$k.ToUpper() } else { [byte][System.Windows.Forms.Keys]$k } } }
            }
            # SDL reads scan codes, so send them with the virtual keys
            foreach ($vk in $vks) { [W]::keybd_event([byte]$vk, [byte][W]::MapVirtualKey($vk, 0), 0, [IntPtr]::Zero); Start-Sleep -Milliseconds 40 }
            Start-Sleep -Milliseconds 60
            [array]::Reverse($vks); foreach ($vk in $vks) { [W]::keybd_event([byte]$vk, [byte][W]::MapVirtualKey($vk, 0), 2, [IntPtr]::Zero) }
            Write-Output "key $($e.Arg)"
        }
        "close" { [W]::PostMessage($h, 0x10, [IntPtr]::Zero, [IntPtr]::Zero) | Out-Null; Write-Output "WM_CLOSE" }
    }
}
Wait-Until $Seconds
if ($p.HasExited) { Write-Output ("game exited after {0:n1}s with code 0x{1:X8}" -f ((Get-Date) - $t0).TotalSeconds, $p.ExitCode) }
else {
    Write-Output ("game still running after $Seconds s, CPU {0:n1} s: closing it" -f $p.TotalProcessorTime.TotalSeconds)
    $p.CloseMainWindow() | Out-Null
    if (-not $p.WaitForExit(3000)) { Stop-Process -Id $p.Id -Force; Write-Output "killed" }
}
Start-Sleep -Seconds 1
Write-Output "---- $log"
foreach ($f in @($log, "$log.err")) { if (Test-Path $f) { Get-Content $f | Select-Object -Last 60 } }
