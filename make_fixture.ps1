$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Speech
New-Item -ItemType Directory -Force -Path data | Out-Null
$voice = New-Object System.Speech.Synthesis.SpeechSynthesizer
try {
    $voice.SetOutputToWaveFile((Join-Path (Get-Location) "data\voice.wav"))
    $voice.Speak("Welcome to our video editing demonstration.")
} finally {
    $voice.Dispose()
}
.venv\Scripts\python.exe -c "import backend.main,subprocess,sys; subprocess.run(sys.argv[1:],check=True)" ffmpeg -v error -y -f lavfi -i 'testsrc2=duration=5:size=320x180:rate=25' -f lavfi -i 'color=blue:duration=5:size=320x180:rate=25' -i data/voice.wav -filter_complex '[0:v][1:v]concat=n=2:v=1:a=0[v];[2:a]asplit[a][b];[a]adelay=500:all=1[c];[b]adelay=5500:all=1[d];[c][d]amix=inputs=2,apad=whole_dur=10[s]' -map '[v]' -map '[s]' data/intelligence.mp4
exit $LASTEXITCODE

