using System;
using System.Diagnostics;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using System.Drawing;
using System.Drawing.Imaging;


class Program
{
    // -- WinAPI imports
    [DllImport("user32.dll")] static extern bool EnumWindows(EnumWindowsProc lpEnumFunc, IntPtr lParam);
    [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr hWnd, out uint lpdwProcessId);
    [DllImport("user32.dll", CharSet = CharSet.Auto)] static extern int GetWindowText(IntPtr hWnd, StringBuilder lpString, int nMaxCount);
    [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr hWnd);
    [DllImport("user32.dll")] static extern bool GetClientRect(IntPtr hWnd, out RECT lpRect);
    [DllImport("user32.dll")] static extern bool PrintWindow(IntPtr hwnd, IntPtr hdcBlt, uint nFlags);
    [DllImport("user32.dll")] static extern bool ClientToScreen(IntPtr hWnd, ref POINT lpPoint);
    [DllImport("user32.dll")] static extern bool SetWindowPos(IntPtr hWnd, IntPtr hWndInsertAfter, int X, int Y, int cx, int cy, uint uFlags);
    [DllImport("user32.dll")] static extern int GetSystemMetrics(int nIndex);
    delegate bool EnumWindowsProc(IntPtr hWnd, IntPtr lParam);

    const int SM_CXSCREEN = 0;
    const int SM_CYSCREEN = 1;
    static readonly IntPtr HWND_TOP = IntPtr.Zero;
    const uint SWP_NOZORDER = 0x0004;
    const uint SWP_SHOWWINDOW = 0x0040;

    struct POINT { public int X; public int Y; }
    struct RECT { public int Left; public int Top; public int Right; public int Bottom; }

    static void Main(string[] args)
    {
        string exePath = @"C:\Users\WIN!!\Documents\CubeFall\IA\dist";
        string exeName = Path.Combine(exePath, "main.exe");

        if (!File.Exists(exeName))
        {
            Console.WriteLine("Fichier introuvable : " + exeName);
            return;
        }

        var process = new Process();
        process.StartInfo.FileName = exeName;
        process.StartInfo.WorkingDirectory = exePath;
        process.StartInfo.UseShellExecute = false;
        process.Start();

        Console.WriteLine("Lancement du jeu...");
        process.WaitForInputIdle();
        Thread.Sleep(1500);

        Console.WriteLine("Fenêtres ouvertes par le processus (rapide) :");
        ListWindowsForProcess(process.Id);

        // on tente d'attraper la vraie fenêtre : d'abord par PID, sinon heuristique globale
        Console.WriteLine("Recherche de la vraie fenêtre du jeu...");
        IntPtr hWnd = WaitForGameWindowRobust(process.Id, exePath, timeoutMs: 15000);

        if (hWnd == IntPtr.Zero)
        {
            Console.WriteLine("Impossible de trouver une fenêtre valide du jeu après attente.");
            return;
        }

        Console.WriteLine("Fenêtre choisie pour capture détectée !");
        // Optionnel : recentrer / redimensionner si besoin (laisser tel quel si tu veux taille d'origine)
        try
        {
            int screenW = GetSystemMetrics(SM_CXSCREEN);
            int screenH = GetSystemMetrics(SM_CYSCREEN);
            int width = (int)Math.Round(52.8);
            int height = 86;
            int posX = (screenW - width) / 2;
            int posY = (screenH - height) / 2;
            SetWindowPos(hWnd, HWND_TOP, posX, posY, width, height, SWP_NOZORDER | SWP_SHOWWINDOW);
            Console.WriteLine($"Tentative SetWindowPos -> {width}x{height} centré (peut être ignoré par le jeu).");
        }
        catch { /* ignore */ }

        // attendre que la fenêtre ait une taille client > 0
        bool ready = WaitForClientSizePositive(hWnd, 8000);
        if (!ready)
        {
            Console.WriteLine("La fenêtre cible n'a jamais eu une taille client > 0. Abandon.");
            return;
        }

        
        runModel();
        while (true)
        {
            ScreenShotWindow(hWnd, exePath);
            // Console.WriteLine($"screen prise à {DateTime.Now:HH:mm:ss}");

            // Supprimer les vieux fichiers si plus de 500
            var files = new DirectoryInfo(@"C:\Users\WIN!!\Documents\CubeFall\IA\dist\screenshot")
                .GetFiles("*.png")
                .OrderBy(f => f.CreationTime)
                .ToList();

            if (files.Count > 500)
            {
                Console.WriteLine($"Plus de 500 screenshots détectés ({files.Count}). Suppression totale...");
                foreach (var file in files)
                {
                    try
                    {
                        file.Delete();
                        // Console.WriteLine($"Supprimé : {file.Name}");
                    }
                    catch (Exception ex)
                    {
                        Console.WriteLine($"Impossible de supprimer {file.Name} : {ex.Message}");
                    }
                }
            }
            
        }
    }

    static void ScreenShotWindow(IntPtr hwnd, string outDirBase)
    {
        if (!GetClientRect(hwnd, out RECT clientRect))
        {
            Console.WriteLine("GetClientRect a échoué.");
            return;
        }

        int width = clientRect.Right - clientRect.Left;
        int height = clientRect.Bottom - clientRect.Top;

        if (width <= 0 || height <= 0)
        {
            Console.WriteLine($"Taille invalide pour capture : {width}x{height}");
            return;
        }

        using (Bitmap bmp = new Bitmap(width, height))
        {
            using (Graphics g = Graphics.FromImage(bmp))
            {
                IntPtr hdcBitmap = g.GetHdc();
                bool ok = PrintWindow(hwnd, hdcBitmap, 0);
                g.ReleaseHdc(hdcBitmap);

                if (!ok)
                {
                    Console.WriteLine("PrintWindow a retourné false (échec ou rendu non supporté). On va essayer une capture écran fallback.");

                    // fallback: capture from screen using ClientToScreen coords
                    POINT p = new POINT();
                    ClientToScreen(hwnd, ref p);
                    try
                    {
                        using (Graphics gg = Graphics.FromImage(bmp))
                        {
                            gg.CopyFromScreen(p.X, p.Y, 0, 0, new Size(width, height));
                        }
                    }
                    catch (Exception e)
                    {
                        Console.WriteLine("Fallback CopyFromScreen échoué: " + e.Message);
                        return;
                    }
                }
            }

            string screenshotDir = Path.Combine(outDirBase, "screenshot");
            Directory.CreateDirectory(screenshotDir);
            string timestamp = DateTime.Now.ToString("yyyy-MM-dd_HH-mm-ss-fff");
            string savePath = Path.Combine(screenshotDir, $"screenshot_{timestamp}.png");
            bmp.Save(savePath, ImageFormat.Png);
            // Console.WriteLine("Screenshot sauvegardé : " + savePath);
        }
    }

    static bool WaitForClientSizePositive(IntPtr hwnd, int timeoutMs)
    {
        var sw = Stopwatch.StartNew();
        while (sw.ElapsedMilliseconds < timeoutMs)
        {
            if (GetClientRect(hwnd, out RECT r))
            {
                int w = r.Right - r.Left;
                int h = r.Bottom - r.Top;
                if (w > 0 && h > 0) return true;
            }
            Thread.Sleep(150);
        }
        return false;
    }

    static IntPtr WaitForGameWindowRobust(int originalPid, string exePath, int timeoutMs = 10000)
    {
        IntPtr found = IntPtr.Zero;
        var sw = Stopwatch.StartNew();

        // liste d'exclusions de titres communs (loader / IME)
        string[] ignoreTitles = new[] { "PyInstaller Onefile Hidden Window", "Default IME" };

        while (sw.ElapsedMilliseconds < timeoutMs)
        {
            // 1) essayer par PID (peut retourner la loader)
            EnumWindows((hWnd, lParam) =>
            {
                GetWindowThreadProcessId(hWnd, out uint winPid);

                // check visible
                if (!IsWindowVisible(hWnd))
                    return true;

                // get title
                var sb = new StringBuilder(256);
                GetWindowText(hWnd, sb, sb.Capacity);
                string title = sb.ToString();

                // ignore known titles
                foreach (var t in ignoreTitles)
                    if (!string.IsNullOrEmpty(title) && title.IndexOf(t, StringComparison.OrdinalIgnoreCase) >= 0)
                        return true;

                // try to match pid first
                if (winPid == originalPid)
                {
                    // ensure client rect positive
                    if (GetClientRect(hWnd, out RECT rc))
                    {
                        int w = rc.Right - rc.Left;
                        int h = rc.Bottom - rc.Top;
                        if (w > 0 && h > 0)
                        {
                            found = hWnd;
                            return false; // stop enumeration
                        }
                    }
                }

                return true;
            }, IntPtr.Zero);

            if (found != IntPtr.Zero) break;

            // 2) if still not found, try any visible window with positive client area and not in ignore list
            EnumWindows((hWnd, lParam) =>
            {
                if (!IsWindowVisible(hWnd)) return true;

                var sb = new StringBuilder(256);
                GetWindowText(hWnd, sb, sb.Capacity);
                string title = sb.ToString();
                foreach (var t in ignoreTitles)
                    if (!string.IsNullOrEmpty(title) && title.IndexOf(t, StringComparison.OrdinalIgnoreCase) >= 0)
                        return true;

                if (GetClientRect(hWnd, out RECT rc))
                {
                    int w = rc.Right - rc.Left;
                    int h = rc.Bottom - rc.Top;
                    if (w <= 0 || h <= 0) return true;

                    // Try to verify process main module path starts with exePath (best-effort)
                    GetWindowThreadProcessId(hWnd, out uint winPid);
                    try
                    {
                        var p = Process.GetProcessById((int)winPid);
                        string mod = "";
                        try { mod = p.MainModule?.FileName ?? ""; } catch { mod = ""; }
                        if (!string.IsNullOrEmpty(mod) && mod.StartsWith(exePath, StringComparison.OrdinalIgnoreCase))
                        {
                            found = hWnd;
                            return false;
                        }
                    }
                    catch { /* ignore process access exceptions */ }

                    // fallback: take first visible window with positive size (if nothing else)
                    if (found == IntPtr.Zero)
                    {
                        found = hWnd; // candidate
                        // don't stop enumeration yet; prefer to find a better match
                    }
                }
                return true;
            }, IntPtr.Zero);

            if (found != IntPtr.Zero) break;

            Thread.Sleep(250);
        }

        return found;
    }

    static void ListWindowsForProcess(int processId)
    {
        EnumWindows((hWnd, lParam) =>
        {
            GetWindowThreadProcessId(hWnd, out uint winPid);
            if (winPid == processId)
            {
                var sb = new StringBuilder(256);
                GetWindowText(hWnd, sb, sb.Capacity);
                var title = sb.ToString();
                Console.WriteLine("Fenêtre détectée : " + (string.IsNullOrWhiteSpace(title) ? "(vide)" : title));
            }
            return true;
        }, IntPtr.Zero);
    }
    
    static void runModel()
    {
        string pyDir = @"C:\Users\WIN!!\Documents\CubeFall\IA";
        string pyFile = Path.Combine(pyDir, "DRL.py");

        if (!File.Exists(pyFile))
        {
            Console.Error.WriteLine("Fichier introuvable : " + pyFile);
            return;
        }
 
        var process = new Process();
        process.StartInfo.FileName = "python";
        process.StartInfo.Arguments = $"\"{pyFile}\"";
        process.StartInfo.WorkingDirectory = pyDir;
        process.StartInfo.UseShellExecute = false;              // obligatoire
        process.StartInfo.RedirectStandardOutput = true;        // on capte la sortie
        process.StartInfo.RedirectStandardError = true;         // on capte aussi les erreurs
        process.StartInfo.CreateNoWindow = true;                // pas besoin de fenêtre externe

        process.OutputDataReceived += (sender, args) =>
        {
            if (!string.IsNullOrEmpty(args.Data))
                Console.WriteLine(args.Data);                   // affiche le print() Python
        };

        process.ErrorDataReceived += (sender, args) =>
        {
            if (!string.IsNullOrEmpty(args.Data))
                Console.WriteLine("ERR: " + args.Data);         // affiche erreurs Python
        };

        process.Start();
        process.BeginOutputReadLine();
        process.BeginErrorReadLine();



        Console.WriteLine("DRL.py -> 1 from c#");

        // Console.WriteLine(process.StandardOutput.ReadToEnd());
        // Console.WriteLine(process.StandardError.ReadToEnd());
        

        string rePyPath = @"C:\Users\WIN!!\Documents\CubeFall\IA\recopense.py";
        string rePyDir  = Path.GetDirectoryName(rePyPath);

        if (!File.Exists(rePyPath))
        {
            Console.Error.WriteLine("Fichier introuvable : " + rePyPath);
            return;
        }

        var reProcess = new Process();
        reProcess.StartInfo.FileName = "python";
        reProcess.StartInfo.Arguments = $"\"{rePyPath}\"";
        reProcess.StartInfo.WorkingDirectory = rePyDir;
        reProcess.StartInfo.UseShellExecute = false;
        reProcess.StartInfo.RedirectStandardOutput = true;
        reProcess.StartInfo.RedirectStandardError = true;
        reProcess.StartInfo.CreateNoWindow = true;  

        reProcess.OutputDataReceived += (sender, args) =>
        {
            if (!string.IsNullOrEmpty(args.Data))
                Console.WriteLine(args.Data);
        };

        reProcess.ErrorDataReceived += (sender, args) =>
        {
            if (!string.IsNullOrEmpty(args.Data))
                Console.WriteLine("ERR: " + args.Data);
        };

        reProcess.Start();

        reProcess.BeginOutputReadLine();
        reProcess.BeginErrorReadLine();
        

        Console.WriteLine("Reward.py -> 1 from C#");

    }
}

// prbleme reward.txt ecrit rien donc pas de recopense donc nul 
// probleme en solo le click et true mais IA fait rien 