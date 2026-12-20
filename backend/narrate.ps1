$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Speech
$voice = New-Object System.Speech.Synthesis.SpeechSynthesizer
try {
    $voice.SetOutputToWaveFile((Join-Path (Get-Location) 'day.wav'))
    $voice.Speak('The last light of the day falls across the mountains.')
    $voice.SetOutputToNull()
    $voice.SetOutputToWaveFile((Join-Path (Get-Location) 'night.wav'))
    $voice.Speak('As night arrives, the first stars appear above the trees.')
} finally {
    $voice.Dispose()
}
