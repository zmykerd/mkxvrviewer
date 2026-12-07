<img width="1278" height="587" alt="Schermata_20261207_184940" src="https://github.com/user-attachments/assets/aec67d99-f10d-4eff-a2bc-e01a613fa64c" />


# XVR Viewer

Visualizzatore desktop multipiattaforma per DVR/XVR RTSP, sviluppato in Python con PySide6, OpenCV e PyAV.

**Italiano** · Compatibile con Linux, Windows e macOS tramite build native separate. Il progetto non è affiliato né approvato da Comelit o Herospeed.

## Funzionalità

- Visualizzazione multi-canale RTSP su TCP, con avvio scaglionato e riconnessione automatica con backoff.
- Mainstream e Substream selezionabili dalla toolbar.
- Modalità video **Riempi (crop)**, **Adatta (proporzioni)** e **Stira**.
- Doppio click per isolare una telecamera e passare al fullscreen; doppio click, `Esc` e `F11` per la navigazione.
- Zoom digitale con rotella (fino a 8×), centrato sul cursore, e pan con trascinamento.
- Orologio locale con data, ora e secondi.
- Audio RTSP: demux e decodifica audio/video sulla **stessa connessione RTSP per canale**; comando `AUDIO` / `MUTO` indipendente su ogni riquadro.
- Dialog di login, verifica RTSP e rilevamento dei preset URL.
- Salvataggio password facoltativo in `.pass.txt`, cifrato con AES-256-GCM; portachiavi del sistema preferito e fallback legato alla macchina.
- Log applicativi rotanti su file, anche nelle build PyInstaller senza console.

## Audio

L'audio viene letto dalla traccia audio presente nello stesso URL RTSP del video. PyAV/FFmpeg demultiplexa la sessione e ricampiona l'audio nel formato supportato dal dispositivo di uscita predefinito; Qt Multimedia lo riproduce.

Ogni riquadro ha un pulsante indipendente:

- `AUDIO`: audio del canale abilitato.
- `MUTO`: audio del canale silenziato.

L'audio è abilitato inizialmente per tutti i canali che espongono una traccia audio. Il sistema operativo miscela i flussi audio attivi. Il pulsante resta utilizzabile anche se il flusso corrente non contiene audio, per predisporre il canale a un eventuale microfono futuro: la traccia deve comunque essere esposta dal DVR nel relativo stream RTSP. Il programma usa la prima traccia audio del canale; non effettua registrazione audio.

> Nota: la disponibilità audio dipende dal DVR, dal firmware, dalla configurazione del canale, dal profilo RTSP selezionato e dal microfono. Se il Substream non contiene una traccia audio, selezionare Mainstream o configurare il DVR affinché la includa.

## Requisiti

- Python **3.12 o superiore** (richiesto da PyAV 19).
- Un dispositivo di uscita audio configurato nel sistema per la riproduzione.
- Accesso di rete al DVR e un URL RTSP supportato.
- Per la build standard x64: Windows x64, Linux x86-64 con glibc 2.34+, oppure macOS 14+. Le wheel correnti di PySide6-Addons 6.11.3 e delle altre dipendenze impongono limiti di ABI/OS; Linux ARM64 richiede glibc 2.39+. Verificare sempre la matrice delle wheel per l'architettura scelta.

Installazione in ambiente virtuale:

```bash
python -m venv .venv
```

Linux/macOS:

```bash
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements-build.txt
python xvr_viewer.py
```

Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements-build.txt
python .\xvr_viewer.py
```

Usare `opencv-python-headless`, non `opencv-python`: quest'ultimo può includere plugin Qt che entrano in conflitto con PySide6. `PySide6-Addons` è dichiarato esplicitamente perché contiene `PySide6.QtMultimedia` (inclusi `QAudioSink` e `QMediaDevices`); il pacchetto `PySide6` da solo può risultare incompleto se è stata installata soltanto la variante Essentials. PyAV fornisce il backend FFmpeg per il demux e la decodifica RTSP/audio/video.

Il file `requirements-build.txt` fissa PySide6 e PySide6-Addons alla stessa versione 6.11.3: `QtMultimedia` è contenuto nel wheel Addons. Dopo l'installazione, verificare gli import con:

```bash
python -c "from PySide6.QtMultimedia import QAudioFormat, QAudioSink, QMediaDevices, QtAudio; import av, cv2, numpy, cryptography, keyring; print('Dipendenze OK')"
```

Usare sempre `python -m pip` con lo stesso interprete usato per avviare `xvr_viewer.py`; evitare di mischiare PySide6 installato via APT con quello installato via pip.

## Build PyInstaller `--onefile`

PyInstaller include l'interprete Python, i moduli importati e le librerie native raccolte nel bundle. **Non esiste un unico binario eseguibile nativamente su Windows, Linux e macOS**: serve una build `--onefile` distinta per ogni OS e architettura. La documentazione PyInstaller specifica che non è un cross-compiler.

Installare i requisiti nell'ambiente virtuale del sistema di destinazione e lanciare il builder integrato:

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements-build.txt
python build_onefile.py
```

`build_onefile.py` controlla prima che siano importabili PySide6.QtMultimedia, OpenCV, NumPy, PyAV, cryptography, keyring e PyInstaller; quindi invoca PyInstaller con raccolta esplicita di OpenCV, FFmpeg/PyAV, Qt Multimedia, crittografia e keyring. Gli hook Qt ufficiali di PyInstaller raccolgono inoltre le dipendenze e i plugin necessari.

Output tipico in `dist/`:

- Windows x64: `dist/XVRViewer.exe`
- Linux x86-64: `dist/XVRViewer`
- macOS: `dist/XVRViewer.app`. Con `--windowed`, PyInstaller crea il bundle Finder `.app`; nella workflow GitHub il bundle viene distribuito come ZIP. Il onefile viene estratto temporaneamente a ogni avvio.

Il bundle elimina la necessità di installare Python e i pacchetti Python sulla macchina dell'utente, ma non può incorporare kernel, driver video/audio, server grafico, glibc o servizi audio del sistema operativo. Linux deve avere il runtime grafico e audio compatibile; Windows può richiedere componenti di sistema come il Visual C++ Runtime.

La matrice delle wheel correnti limita le piattaforme testabili: Windows x64 (Windows ARM64 non è incluso nella build standard perché la wheel OpenCV corrente non offre `win_arm64`); Linux x86-64 (glibc 2.34+) e ARM64 (glibc 2.39+); macOS 14+ per Intel e Apple Silicon con le versioni correnti di PyAV/OpenCV. Per altre architetture o sistemi meno recenti occorre verificare le wheel o compilare le dipendenze native da sorgente.

La build include le librerie FFmpeg distribuite con PyAV e i componenti Qt Multimedia raccolti da PyInstaller. Per i dettagli e la risoluzione dei problemi consultare [`BUILD_PYINSTALLER.md`](BUILD_PYINSTALLER.md).

## Build automatiche con GitHub Actions

Il repository include la workflow [`Build XVR Viewer`](.github/workflows/build.yml). Per attivarla, copia nella **radice del repository** le tre icone che hai creato, mantenendo esattamente questi nomi:

```text
icon.png
icon.ico
icon.icns
```

`icon.png` viene incluso come risorsa runtime e usato da Qt per l'icona della finestra; `icon.ico` viene applicato all'eseguibile Windows; `icon.icns` viene applicato al bundle macOS. Su Linux l'eseguibile ELF non ha un formato icona incorporato standard: Qt usa `icon.png` durante l'esecuzione. La risorsa PNG viene inclusa nel bundle `--onefile`. L'icona Base64 originale `ICON_B64` rimane invariata come fallback.

La workflow compila in parallelo su runner GitHub nativi:

- Linux x86-64 (`ubuntu-22.04`)
- Linux ARM64 (`ubuntu-24.04-arm`)
- Windows x86-64 (`windows-2025`)
- macOS Intel x86-64 (`macos-15-intel`)
- macOS Apple Silicon ARM64 (`macos-15`)

La compilazione parte su push verso `main`/`master`, sulle pull request e manualmente da **Actions → Build XVR Viewer → Run workflow**. I pacchetti sono disponibili come artifact della run. Quando viene pubblicato un tag che inizia con `v` (per esempio `v1.0.0`), la workflow crea o aggiorna automaticamente una GitHub Release allegando i quattro pacchetti e i rispettivi checksum SHA-256.

Esempio per pubblicare la release:

```bash
git add .github/workflows/build.yml build_onefile.py xvr_viewer.py README.md BUILD_PYINSTALLER.md icon.png icon.ico icon.icns
git commit -m "Add cross-platform GitHub Actions builds"
git push origin main

git tag v1.0.0
git push origin v1.0.0
```

La workflow produce pacchetti distinti: `.tar.gz` per Linux e `.zip` per Windows/macOS. Il bundle macOS contiene `XVRViewer.app`. I binari macOS non sono firmati/notarizzati automaticamente: per distribuirli senza gli avvisi di Gatekeeper occorre configurare certificati Apple Developer e notarizzazione tramite GitHub Secrets. Anche il binario Windows non è firmato digitalmente.

La build è nativa per ciascun runner; non è un singolo binario eseguibile su tutti i sistemi. I runner e le relative architetture sono selezionati esplicitamente per rendere riproducibili le build.

## Password e file locali

Il salvataggio della password è **facoltativo**. Quando è selezionato, il programma crea `.pass.txt` accanto allo script o all'eseguibile (per un bundle macOS, accanto al bundle `.app`). Il contenuto è cifrato e autenticato con AES-256-GCM.

La chiave viene cercata prima nel portachiavi nativo (Windows Credential Locker, macOS Keychain o Secret Service/KWallet). Se non è disponibile un backend nativo accettato, viene usata una chiave derivata da identificatori locali dell'utente/macchina con PBKDF2-HMAC-SHA256 e salt casuale. Il fallback evita il salvataggio in chiaro e normalmente rende il file non trasferibile su un altro computer, ma **non equivale a una chiave custodita in un hardware/OS keystore**: un utente locale con accesso al profilo e conoscenze tecniche può ricavare gli identificatori di macchina. Proteggere quindi anche l'account del sistema operativo e la cartella dell'applicazione.

La cancellazione di `.pass.txt` rimuove il salvataggio e fa richiedere nuovamente la password. Non pubblicare né committare questo file. È incluso in `.gitignore`.

<img width="1273" height="760" alt="Schermata_20261207_185005" src="https://github.com/user-attachments/assets/e94c8cd1-ed17-42e1-92e1-af13c50fb03b" />


## Rete e compatibilità RTSP

- Il viewer si collega direttamente all'endpoint RTSP configurato e forza TCP.
- Il programma supporta RTSP standard accessibile a FFmpeg/PyAV. **La crittografia RTSP proprietaria del firmware Comelit/Herospeed non è implementata**: non va confusa con TLS/SSL P2P.
- Non esporre RTSP su Internet senza VPN/firewall e senza una valutazione di sicurezza. Non inserire password reali in issue, screenshot o log condivisi.
- Le credenziali non vengono stampate nei log; `safe_url()` maschera gli URL mostrati.

## Log

Il log `xvr-viewer.log` è salvato in una directory utente:

- Windows: `%LOCALAPPDATA%\XVRViewer\Logs`
- macOS: `~/Library/Logs/XVRViewer`
- Linux: `${XDG_STATE_HOME:-~/.local/state}/xvr-viewer/logs`

## Licenza

Il codice del progetto è distribuito con licenza [MIT](LICENSE). Le dipendenze di terze parti mantengono le rispettive licenze: consultare i relativi progetti, in particolare Qt/PySide6 (LGPL/GPL o licenza commerciale), OpenCV (Apache 2.0 e terze parti), PyAV (BSD-3-Clause e librerie FFmpeg incluse), cryptography, keyring e PyInstaller. Prima di pubblicare binari, distribuire anche gli avvisi e i testi di licenza richiesti dai componenti effettivamente inclusi; la licenza MIT si applica al codice originale del progetto, non alle dipendenze.

## Contributi e segnalazioni

Issue e merge/pull request sono benvenute. Per segnalare un problema indicare sistema operativo, versione Python, versione del pacchetto, backend audio disponibile e messaggi del log. Rimuovere prima indirizzi pubblici, nomi utente, seriali, credenziali e altri dati sensibili.
