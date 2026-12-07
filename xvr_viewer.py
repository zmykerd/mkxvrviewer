#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
XVR Viewer
==========

Client multi-canale per registratori XVR/NVR con acquisizione RTSP.

Funzionalità principali:
- autenticazione RTSP con verifica preventiva delle credenziali;
- rilevamento sequenziale dei template URL supportati dal dispositivo;
- acquisizione video e audio sulla stessa sessione RTSP per canale;
- visualizzazione multi-camera, zoom digitale, panoramica e fullscreen;
- controllo audio indipendente per ciascun canale;
- riconnessione automatica con backoff esponenziale;
- persistenza opzionale delle credenziali mediante cifratura autenticata.

Dipendenze e avvio:
    python -m pip install -r requirements-build.txt
    python xvr_viewer.py

OpenCV deve utilizzare la distribuzione headless per evitare conflitti tra i
plugin Qt inclusi in OpenCV e il runtime PySide6. Su Debian/Ubuntu, il plugin
QPA xcb richiede il pacchetto di sistema libxcb-cursor0 quando si usa X11.

Build PyInstaller onefile (da eseguire nativamente su ogni piattaforma):
    python build_onefile.py

Asset richiesti nella directory del progetto: icon.png; icon.ico su Windows;
icon.icns su macOS. PyInstaller raccoglie i plugin Qt tramite i propri hook.
Non sovrascrivere QT_PLUGIN_PATH o QT_QPA_PLATFORM_PLUGIN_PATH: i runtime
hook configurano i percorsi relativi al bundle.
"""
from __future__ import annotations

import base64
import datetime
import getpass
import hashlib
import json
import logging
from logging.handlers import RotatingFileHandler
import os
import platform
from pathlib import Path
import subprocess
import re
import secrets
import socket
import sys
import threading
import time
import uuid
from dataclasses import dataclass, field, replace
from urllib.parse import quote

# Il portachiavi nativo è il backend primario; il fallback locale usa PBKDF2 e AES-GCM.
# L'assenza di keyring non disabilita la funzione di memorizzazione.
try:
    import keyring as _keyring  # noqa: E402
except Exception:  # noqa: BLE001
    _keyring = None

try:
    from cryptography.exceptions import InvalidTag  # noqa: E402
    from cryptography.hazmat.primitives import hashes  # noqa: E402
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM  # noqa: E402
    from cryptography.hazmat.primitives.kdf.hkdf import HKDF  # noqa: E402
except Exception:  # noqa: BLE001
    class _InvalidTagFallback(Exception):
        pass
    InvalidTag = _InvalidTagFallback
    AESGCM = None  # type: ignore[assignment,misc]
    HKDF = None  # type: ignore[assignment,misc]
    hashes = None  # type: ignore[assignment,misc]

# Limita la diagnostica dei backend multimediali senza modificare il logging applicativo.
# Le opzioni FFmpeg della sessione RTSP vengono passate a PyAV tramite av.open().
os.environ["OPENCV_LOG_LEVEL"] = "ERROR"
os.environ["OPENCV_VIDEOIO_DEBUG"] = "0"

import av  # noqa: E402
import cv2  # noqa: E402
import numpy as np  # noqa: E402
from PySide6.QtCore import QEvent, QIODevice, QObject, QPointF, QSettings, Qt, QThread, QTimer, Signal  # noqa: E402
from PySide6.QtGui import QAction, QIcon, QImage, QKeySequence, QPixmap  # noqa: E402
from PySide6.QtMultimedia import QAudioFormat, QAudioSink, QMediaDevices, QtAudio  # noqa: E402
from PySide6.QtWidgets import (  # noqa: E402
    QApplication, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout,
    QGridLayout, QHBoxLayout, QLabel, QLineEdit, QMainWindow, QMessageBox,
    QPlainTextEdit, QPushButton, QSizePolicy, QSpinBox, QToolButton, QVBoxLayout, QWidget,
)

# Imposta il livello ERROR del backend Video I/O di OpenCV.
try:
    cv2.setLogLevel(2)
except Exception:
    pass
# Limita il log FFmpeg ai messaggi fatali.
try:
    av.logging.set_level(av.logging.FATAL)
except Exception:
    pass

log = logging.getLogger("xvr-viewer")

OPEN_TIMEOUT_MS = 10000
READ_TIMEOUT_MS = 8000
START_STAGGER_MS = 150           # intervallo tra l'avvio dei worker RTSP
BACKOFF_MIN, BACKOFF_MAX = 2.0, 60.0
SWEEP_GAP_S = 1.5               # intervallo tra i tentativi del rilevamento preset
STATUS_LIVE = "LIVE"

# Risorsa PNG incorporata utilizzata come fallback dell'asset esterno.
ICON_B64 = (
    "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"
    "TgAAAABJRU5ErkJggg=="
)


# Template del percorso RTSP. Variabili disponibili:
# {hs}: indice stream Herospeed, calcolato come (canale - 1) * 10 + substream.
# {ch}: numero canale a base 1; {ch0}: numero canale a base 0.
# {sub}: 0 per mainstream, 1 per substream.
# {stream}: "main" o "sub"; {streamlong}: "main" o "substream".
# {hik}: identificativo stream Hikvision, calcolato come canale * 100 + 1 + substream.
# {user} e {pw}: credenziali utilizzate nella composizione del percorso.
PRESETS: dict[str, str] = {
    "Comelit / Herospeed XVR (/0, /10, /20...)": "/{hs}",
    "Comelit / Herospeed IP (/ip1/0...)": "/ip{ch}/{sub}",
    "Comelit / Herospeed alt (/ch01/0...)": "/ch{ch:02d}/{sub}",
    "Comelit Smart (stile telecamere: /0 /1)": "/{sub}",
    "Comelit/TVT: chID + streamType": "/chID={ch}&streamType={stream}",
    "Comelit/TVT: ?chID + streamType": "/?chID={ch}&streamType={stream}",
    "Comelit/TVT: streamType=substream": "/chID={ch}&streamType={streamlong}",
    "Hi35xx generico": "/live/ch{ch0:02d}_{sub}",
    "Dahua-like": "/cam/realmonitor?channel={ch}&subtype={sub}",
    "Hikvision-like": "/Streaming/Channels/{hik}",
    "Uniview-like": "/unicast/c{ch}/s{sub}/live",
    "Xiongmai-like": "/user={user}_password={pw}_channel={ch}_stream={sub}.sdp?real_stream",
    "Generico /h264": "/h264/ch{ch}/{stream}/av_stream",
    "Personalizzato": "",
}


# --------------------------------------------------------------------------- #
# Modello dati e costruzione URL
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class Settings:
    host: str
    port: int
    user: str
    password: str = field(repr=False)   # esclusa dalla rappresentazione del dataclass
    template: str
    channels: int


def build_path(s: Settings, ch: int, sub: int, mask: bool = False) -> str:
    path = s.template.format(
        hs=(ch - 1) * 10 + sub,
        ch=ch, ch0=ch - 1, sub=sub, stream="sub" if sub else "main",
        streamlong="substream" if sub else "main", hik=ch * 100 + 1 + sub,
        user=s.user, pw="***" if mask else s.password,
    )
    return path if path.startswith("/") else "/" + path


def build_urls(s: Settings, ch: int, sub: int) -> tuple[str, str]:
    """Ritorna (url_senza_credenziali, url_con_credenziali).

    Le credenziali nell'URL sono percent-encoded: una password con '@', ':'
    o '/' non rompe il parsing. Per i log usare safe_url(), non questi URL:
    con template come Xiongmai la password sta anche nel path.
    """
    path = build_path(s, ch, sub)
    plain = f"rtsp://{s.host}:{s.port}{path}"
    auth = (f"rtsp://{quote(s.user, safe='')}:{quote(s.password, safe='')}"
            f"@{s.host}:{s.port}{path}")
    return plain, auth


def safe_url(s: Settings, ch: int, sub: int) -> str:
    """URL adatto ai log: nessuna credenziale, password mascherata nel path."""
    return f"rtsp://{s.host}:{s.port}{build_path(s, ch, sub, mask=True)}"


# --------------------------------------------------------------------------- #
# Probe RTSP (DESCRIBE) con Basic/Digest su singolo socket TCP
# --------------------------------------------------------------------------- #
@dataclass
class ProbeResult:
    ok: bool
    message: str
    kind: str = "other"     # classificazione dell'esito del probe


def _md5(text: str) -> str:
    return hashlib.md5(text.encode("utf-8"), usedforsecurity=False).hexdigest()


def digest_response(user: str, password: str, realm: str, nonce: str, method: str,
                    uri: str, qop: str | None, nc: str, cnonce: str) -> str:
    """Calcolo della response Digest (RFC 2617 / RFC 7616 con MD5)."""
    ha1 = _md5(f"{user}:{realm}:{password}")
    ha2 = _md5(f"{method}:{uri}")
    if qop:
        return _md5(f"{ha1}:{nonce}:{nc}:{cnonce}:{qop}:{ha2}")
    return _md5(f"{ha1}:{nonce}:{ha2}")


def _parse_params(text: str) -> dict[str, str]:
    return {k.lower(): (q or u) for k, q, u in
            re.findall(r'(\w+)\s*=\s*(?:"([^"]*)"|([^,\s]+))', text)}


def build_authorization(challenges: list[str], method: str, uri: str,
                        user: str, password: str) -> str | None:
    digest = next((c for c in challenges if c.lower().startswith("digest")), None)
    if digest:
        p = _parse_params(digest.split(None, 1)[1] if " " in digest else "")
        if "realm" not in p or "nonce" not in p:
            return None
        qops = [q.strip() for q in p.get("qop", "").split(",") if q.strip()]
        qop = "auth" if "auth" in qops else None
        nc, cnonce = "00000001", secrets.token_hex(8)
        resp = digest_response(user, password, p["realm"], p["nonce"], method,
                               uri, qop, nc, cnonce)
        h = (f'Digest username="{user}", realm="{p["realm"]}", nonce="{p["nonce"]}", '
             f'uri="{uri}", response="{resp}"')
        if qop:
            h += f', qop={qop}, nc={nc}, cnonce="{cnonce}"'
        if "opaque" in p:
            h += f', opaque="{p["opaque"]}"'
        return h
    if any(c.lower().startswith("basic") for c in challenges):
        return "Basic " + base64.b64encode(f"{user}:{password}".encode()).decode()
    return None


def _build_describe_req(uri: str, cseq: int, authorization: str | None = None) -> bytes:
    lines = [f"DESCRIBE {uri} RTSP/1.0", f"CSeq: {cseq}",
             "User-Agent: xvr-viewer/1.0", "Accept: application/sdp"]
    if authorization:
        lines.append(f"Authorization: {authorization}")
    return ("\r\n".join(lines) + "\r\n\r\n").encode()


def _recv_rtsp_response(sk: socket.socket) -> tuple[int, str, dict[str, list[str]]]:
    buf = b""
    while b"\r\n\r\n" not in buf and len(buf) < 16384:
        chunk = sk.recv(4096)
        if not chunk:
            break
        buf += chunk
    if not buf:
        raise ConnectionError(
            "connessione chiusa dal dispositivo senza risposta "
            "(servizio RTSP sovraccarico, disabilitato o non RTSP)"
        )
    head_bytes, _, rest = buf.partition(b"\r\n\r\n")
    head = head_bytes.decode("latin-1")
    rows = head.split("\r\n")
    m = re.match(r"RTSP/\d\.\d\s+(\d{3})\s*(.*)", rows[0])
    if not m:
        raise ValueError(f"risposta non RTSP: {rows[0][:60]!r}")
    headers: dict[str, list[str]] = {}
    for row in rows[1:]:
        if ":" in row:
            k, v = row.split(":", 1)
            headers.setdefault(k.strip().lower(), []).append(v.strip())
    try:
        clen = int(headers.get("content-length", ["0"])[0])
    except ValueError:
        clen = 0
    need = min(max(clen, 0), 65536) - len(rest)
    while need > 0:
        chunk = sk.recv(min(4096, need))
        if not chunk:
            break
        need -= len(chunk)
    return int(m.group(1)), m.group(2), headers


def probe_rtsp(s: Settings, ch: int = 1, sub: int = 1, timeout: float = 5.0) -> ProbeResult:
    """Al massimo 2 richieste DESCRIBE sullo stesso socket TCP (con fallback
    su nuovo socket solo se il server chiude la connessione dopo il 401)."""
    uri, _ = build_urls(s, ch, sub)
    try:
        with socket.create_connection((s.host, s.port), timeout=timeout) as sk:
            sk.settimeout(timeout)
            sk.sendall(_build_describe_req(uri, 1))
            code, _reason, hdr = _recv_rtsp_response(sk)
            server = hdr.get("server", [""])[0]
            tag = f" (Server: {server})" if server else ""
            if code == 401:
                auth = build_authorization(hdr.get("www-authenticate", []), "DESCRIBE",
                                           uri, s.user, s.password)
                if auth is None:
                    return ProbeResult(False, f"401 con schema di autenticazione non supportato{tag}")
                req2 = _build_describe_req(uri, 2, auth)
                conn_hdr = ",".join(hdr.get("connection", [])).lower()
                if "close" in conn_hdr:
                    with socket.create_connection((s.host, s.port), timeout=timeout) as sk2:
                        sk2.settimeout(timeout)
                        sk2.sendall(req2)
                        code, _reason, hdr = _recv_rtsp_response(sk2)
                else:
                    try:
                        sk.sendall(req2)
                        code, _reason, hdr = _recv_rtsp_response(sk)
                    except (OSError, ConnectionError):
                        with socket.create_connection((s.host, s.port), timeout=timeout) as sk2:
                            sk2.settimeout(timeout)
                            sk2.sendall(req2)
                            code, _reason, hdr = _recv_rtsp_response(sk2)
                if code == 401:
                    return ProbeResult(
                        False,
                        "401 anche con le credenziali: password errata oppure "
                        "autenticazione/path RTSP diverso da quello atteso. Non "
                        "ritentare a raffica: rischi il blocco dell'account sul recorder.",
                        "auth_rejected",
                    )
        if code == 200:
            return ProbeResult(True, f"OK: path e credenziali validi{tag}", "ok")
        if code == 404:
            return ProbeResult(False, "404: path RTSP non valido per questo dispositivo.", "not_found")
        return ProbeResult(False, f"Risposta RTSP inattesa: {code}{tag}")
    except (OSError, ValueError) as exc:
        return ProbeResult(False, f"Errore di rete/protocollo: {exc}", "net")


def sweep_presets(s: Settings, stop: threading.Event, progress=None,
                  gap: float = SWEEP_GAP_S) -> list[tuple[str, ProbeResult]]:
    """Prova i preset sul canale 1 (substream), uno alla volta e con pausa."""
    results: list[tuple[str, ProbeResult]] = []

    def say(msg: str) -> None:
        log.info(msg)
        if progress:
            progress(msg)

    for name, tpl in PRESETS.items():
        if not tpl or stop.is_set():
            continue
        try:
            res = probe_rtsp(replace(s, template=tpl), ch=1, sub=1)
        except (KeyError, IndexError, ValueError) as exc:
            res = ProbeResult(False, f"template non valido: {exc}")
        results.append((name, res))
        say(f"{name}: {res.message}")
        if res.ok:
            break
        if res.kind == "auth_rejected":
            say("Sweep interrotto: il recorder rifiuta le credenziali. Verifica utente/"
                "password e le impostazioni di autenticazione RTSP prima di riprovare.")
            break
        if res.kind == "net":
            say("Sweep interrotto: il recorder non risponde in modo regolare. "
                "Controllane lo stato prima di riprovare.")
            break
        stop.wait(gap)
    return results


def app_icon() -> QIcon:
    """Carica l'asset PNG del progetto, usando l'icona incorporata come fallback."""
    # In modalità onefile gli asset sono estratti in sys._MEIPASS; in esecuzione
    # sorgente vengono cercati accanto al modulo. ICON_B64 fornisce il fallback.
    bundle_root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    png_path = bundle_root / "icon.png"
    if png_path.is_file():
        icon = QIcon(str(png_path))
        if not icon.isNull():
            return icon
        log.warning("icon.png presente ma non leggibile; uso l'icona incorporata.")

    raw = ICON_B64.strip()
    if not raw:
        return QIcon()
    data = base64.b64decode(raw)
    pix = QPixmap()
    pix.loadFromData(data, "PNG")
    return QIcon(pix)


# --------------------------------------------------------------------------- #
# Pipeline audio: demux RTSP per canale e riproduzione tramite Qt Multimedia.
# --------------------------------------------------------------------------- #
class AudioQueueDevice(QIODevice):
    """Coda PCM thread-safe letta da QAudioSink; overflow taglia i campioni vecchi."""

    def __init__(self, bytes_per_frame: int, max_buffer_bytes: int, parent=None):
        super().__init__(parent)
        self._lock = threading.Lock()
        self._buffer = bytearray()
        self._bytes_per_frame = max(1, int(bytes_per_frame))
        self._max_buffer_bytes = max(self._bytes_per_frame, int(max_buffer_bytes))
        self.open(QIODevice.OpenModeFlag.ReadOnly)

    def push(self, data: bytes) -> None:
        if not data:
            return
        frame = self._bytes_per_frame
        payload = data[:len(data) - (len(data) % frame)]
        if not payload:
            return
        with self._lock:
            self._buffer.extend(payload)
            if len(self._buffer) > self._max_buffer_bytes:
                overflow = len(self._buffer) - self._max_buffer_bytes
                overflow = ((overflow + frame - 1) // frame) * frame
                del self._buffer[:overflow]
        self.readyRead.emit()

    def clear(self) -> None:
        with self._lock:
            self._buffer.clear()

    def readData(self, maxlen: int) -> bytes:  # noqa: N802 - Qt API
        if maxlen <= 0:
            return b""
        frame = self._bytes_per_frame
        if maxlen < frame:
            return b"\x00" * maxlen
        requested = maxlen - (maxlen % frame)
        with self._lock:
            count = min(requested, len(self._buffer))
            count -= count % frame
            if count:
                result = bytes(self._buffer[:count])
                del self._buffer[:count]
            else:
                result = b""
        return result

    def writeData(self, data) -> int:  # noqa: N802 - Qt API
        return -1

    def bytesAvailable(self) -> int:  # noqa: N802 - Qt API
        with self._lock:
            buffered = len(self._buffer)
        return buffered + super().bytesAvailable()

    def isSequential(self) -> bool:  # noqa: N802 - Qt API
        return True


class AudioChannelOutput(QObject):
    """Un sink per telecamera; il sistema operativo miscela i sink attivi."""

    def __init__(self, idx: int, device, audio_format, bytes_per_frame: int,
                 sample_rate: int, parent=None):
        super().__init__(parent)
        self.idx = idx
        self._device = device
        self._format = audio_format
        self._queue = AudioQueueDevice(
            bytes_per_frame,
            int(sample_rate * bytes_per_frame * 0.65),
            self,
        )
        self._sink = None
        self._enabled = True
        self._error_reported = False

    def set_enabled(self, enabled: bool) -> None:
        self._enabled = bool(enabled)
        if not self._enabled:
            self._queue.clear()
            if self._sink is not None:
                sink, self._sink = self._sink, None
                sink.reset()
                sink.stop()
                sink.deleteLater()

    def push(self, pcm: bytes) -> None:
        if not self._enabled or not pcm:
            return
        self._queue.push(pcm)
        if self._sink is None:
            try:
                sink = QAudioSink(self._device, self._format, self)
                sink.setVolume(0.65)
                sink.start(self._queue)
                if sink.error() != QtAudio.Error.NoError:
                    if not self._error_reported:
                        log.warning("CH%d: uscita audio non disponibile (errore Qt %s)",
                                    self.idx + 1, sink.error())
                        self._error_reported = True
                    sink.stop()
                    sink.deleteLater()
                    self._queue.clear()
                    return
                self._sink = sink
                log.info("CH%d: riproduzione audio attiva", self.idx + 1)
            except Exception as exc:
                if not self._error_reported:
                    log.warning("CH%d: impossibile inizializzare l'uscita audio (%s)",
                                self.idx + 1, type(exc).__name__)
                    self._error_reported = True
                self._queue.clear()

    def flush(self) -> None:
        """Scarta l'audio già accodato quando la traccia si disconnette."""
        self._queue.clear()
        if self._sink is not None:
            sink, self._sink = self._sink, None
            sink.reset()
            sink.stop()
            sink.deleteLater()

    def stop(self) -> None:
        self.flush()


class AudioOutputManager(QObject):
    """Configura un formato PCM comune e gestisce mute/uscita per ogni canale."""

    def __init__(self, channels: int, parent=None):
        super().__init__(parent)
        self.available = False
        self.resampler_spec = None
        self._outputs: list[AudioChannelOutput] = []
        try:
            device = QMediaDevices.defaultAudioOutput()
            if device.isNull():
                raise RuntimeError("nessun dispositivo audio predefinito")
            audio_format = device.preferredFormat()
            enum = QAudioFormat.SampleFormat
            sample_map = {
                enum.UInt8: "u8",
                enum.Int16: "s16",
                enum.Int32: "s32",
                enum.Float: "flt",
            }
            av_format = sample_map.get(audio_format.sampleFormat())
            sample_rate = int(audio_format.sampleRate())
            channel_count = int(audio_format.channelCount())
            if not av_format or sample_rate <= 0 or channel_count <= 0:
                raise RuntimeError("formato audio del dispositivo non supportato")
            layouts = {
                1: "mono", 2: "stereo", 3: "2.1", 4: "quad",
                5: "5.0", 6: "5.1", 7: "6.1", 8: "7.1",
            }
            layout = layouts.get(channel_count)
            if layout is None:
                raise RuntimeError(f"layout audio a {channel_count} canali non supportato")
            bytes_per_sample = {"u8": 1, "s16": 2, "s32": 4, "flt": 4}[av_format]
            bytes_per_frame = channel_count * bytes_per_sample
            self.resampler_spec = {
                "format": av_format,
                "layout": layout,
                "rate": sample_rate,
            }
            self.available = True
            self._outputs = [
                AudioChannelOutput(i, device, audio_format, bytes_per_frame, sample_rate, self)
                for i in range(channels)
            ]
            log.info("Audio output: %s, %d Hz, %d canali, formato %s",
                     device.description(), sample_rate, channel_count, av_format)
        except Exception as exc:
            self.available = False
            self.resampler_spec = None
            log.warning("Audio disabilitato: %s", exc)

    def set_enabled(self, idx: int, enabled: bool) -> None:
        if 0 <= idx < len(self._outputs):
            self._outputs[idx].set_enabled(enabled)

    def feed(self, idx: int, pcm: bytes) -> None:
        if self.available and 0 <= idx < len(self._outputs):
            self._outputs[idx].push(pcm)

    def flush(self, idx: int) -> None:
        if 0 <= idx < len(self._outputs):
            self._outputs[idx].flush()

    def stop(self) -> None:
        for output in self._outputs:
            output.stop()


# --------------------------------------------------------------------------- #
# Worker RTSP: acquisizione e demux video/audio in thread dedicato.
# --------------------------------------------------------------------------- #
class StreamWorker(QThread):
    """Una connessione RTSP per canale; demuxa video e audio fuori dalla GUI."""
    status = Signal(int, str)
    audio_data = Signal(int, bytes)
    audio_track = Signal(int, bool, str)

    def __init__(self, idx: int, url: str, audio_spec=None, parent=None):
        super().__init__(parent)
        self.idx = idx
        self._url = url  # URL autenticato: non registrare nei log
        self._audio_spec = dict(audio_spec) if audio_spec else None
        self._halt = threading.Event()
        self._lock = threading.Lock()
        self._audio_lock = threading.Lock()
        self._frame = None
        self._seq = 0
        self._audio_enabled = True

    def request_stop(self) -> None:
        self._halt.set()

    def set_audio_enabled(self, enabled: bool) -> None:
        with self._audio_lock:
            self._audio_enabled = bool(enabled)

    def _is_audio_enabled(self) -> bool:
        with self._audio_lock:
            return self._audio_enabled

    def latest(self):
        with self._lock:
            return self._frame, self._seq

    def _publish(self, frame) -> None:
        with self._lock:
            self._frame = frame
            if frame is not None:
                self._seq += 1

    def run(self) -> None:
        backoff = BACKOFF_MIN
        options = {
            "rtsp_transport": "tcp",
            "analyzeduration": "500000",
            "probesize": "262144",
            "max_delay": "0",
        }
        while not self._halt.is_set():
            self.status.emit(self.idx, "Connessione...")
            self.audio_track.emit(self.idx, False, "")
            container = None
            reason = "Connessione fallita"
            try:
                container = av.open(
                    self._url,
                    mode="r",
                    options=options,
                    timeout=(OPEN_TIMEOUT_MS / 1000.0, READ_TIMEOUT_MS / 1000.0),
                )
                video_streams = container.streams.video
                audio_streams = container.streams.audio
                if not video_streams:
                    raise RuntimeError("nessuna traccia video nel flusso RTSP")
                video_stream = video_streams[0]
                audio_stream = audio_streams[0] if audio_streams else None
                try:
                    video_stream.codec_context.thread_count = 1
                except Exception:
                    pass

                resampler = None
                if audio_stream is not None:
                    codec_name = getattr(audio_stream.codec_context, "name", None) or "audio"
                    sample_rate = int(getattr(audio_stream, "rate", 0) or
                                      getattr(audio_stream.codec_context, "sample_rate", 0) or 0)
                    audio_info = f"{codec_name}, {sample_rate or '?'} Hz"
                    log.info("CH%d: traccia audio rilevata (%s)", self.idx + 1, audio_info)
                    self.audio_track.emit(self.idx, True, audio_info)
                    if self._audio_spec is not None:
                        resampler = av.AudioResampler(**self._audio_spec)
                else:
                    log.info("CH%d: nessuna traccia audio RTSP", self.idx + 1)
                    self.audio_track.emit(self.idx, False, "Nessuna traccia audio RTSP")

                started_at = time.monotonic()
                log.info("CH%d: stream aperto (PyAV, RTSP/TCP)", self.idx + 1)
                self.status.emit(self.idx, STATUS_LIVE)
                active_streams = [video_stream]
                if audio_stream is not None:
                    active_streams.append(audio_stream)

                for packet in container.demux(active_streams):
                    if self._halt.is_set():
                        break
                    stream_type = packet.stream.type
                    # Il demux prosegue sulla sessione condivisa; la decodifica audio è sospesa
                    # quando il canale è in mute.
                    if stream_type == "audio" and (resampler is None or not self._is_audio_enabled()):
                        continue
                    try:
                        decoded_frames = packet.decode()
                    except Exception as exc:
                        log.debug("CH%d: pacchetto %s non decodificato (%s)",
                                  self.idx + 1, stream_type, type(exc).__name__)
                        continue

                    for decoded in decoded_frames:
                        if self._halt.is_set():
                            break
                        if stream_type == "video":
                            try:
                                frame = decoded.to_ndarray(format="bgr24")
                                self._publish(frame)
                            except Exception as exc:
                                log.debug("CH%d: frame video scartato (%s)",
                                          self.idx + 1, type(exc).__name__)
                        elif stream_type == "audio" and resampler is not None and self._is_audio_enabled():
                            try:
                                for pcm_frame in resampler.resample(decoded):
                                    if self._is_audio_enabled() and pcm_frame.planes:
                                        pcm = pcm_frame.planes[0].to_bytes()
                                        if pcm:
                                            self.audio_data.emit(self.idx, pcm)
                            except Exception as exc:
                                log.warning("CH%d: errore decodifica audio (%s)",
                                            self.idx + 1, type(exc).__name__)
                                resampler = None

                reason = "Segnale perso"
                if time.monotonic() - started_at > 10:
                    backoff = BACKOFF_MIN
            except Exception as exc:
                reason = "Errore apertura/decodifica RTSP"
                log.warning("CH%d: %s (%s)", self.idx + 1, reason, type(exc).__name__)
            finally:
                if container is not None:
                    try:
                        container.close()
                    except Exception:
                        log.debug("CH%d: errore durante chiusura RTSP", self.idx + 1,
                                  exc_info=True)
                self._publish(None)
                self.audio_track.emit(self.idx, False, "")

            if self._halt.is_set():
                break
            log.warning("CH%d: %s, nuovo tentativo tra %.0fs", self.idx + 1, reason, backoff)
            self.status.emit(self.idx, f"{reason}, riprovo tra {backoff:.0f}s")
            self._halt.wait(backoff)
            backoff = min(backoff * 2, BACKOFF_MAX)


class ProbeThread(QThread):
    done = Signal(object)

    def __init__(self, settings: Settings, parent=None):
        super().__init__(parent)
        self._s = settings

    def run(self) -> None:
        self.done.emit(probe_rtsp(self._s, ch=1, sub=1))


class SweepThread(QThread):
    progress = Signal(str)
    finished_with = Signal(object)

    def __init__(self, settings: Settings, parent=None):
        super().__init__(parent)
        self._s = settings
        self._halt = threading.Event()

    def request_stop(self) -> None:
        self._halt.set()

    def run(self) -> None:
        self.finished_with.emit(sweep_presets(self._s, self._halt, self.progress.emit))


# --------------------------------------------------------------------------- #
# Widget
# --------------------------------------------------------------------------- #
class VideoTile(QLabel):
    doubleClicked = Signal(int)
    zoomChanged = Signal(int, float)
    audioToggled = Signal(int, bool)

    def __init__(self, idx: int):
        super().__init__()
        self.idx = idx
        self.last_seq = -1
        self._state = "In attesa"
        self._frame = None
        self._display_mode = "fill"
        self._zoom = 1.0
        self._center_x = 0.0
        self._center_y = 0.0
        self._dragging = False
        self._last_pan_pos = None
        self._audio_enabled = True
        self._audio_track_present = False

        # Touch input state: tap recognition, single-finger pan and two-finger pinch.
        self._touch_mode: str | None = None
        self._touch_start_pos: QPointF | None = None
        self._touch_last_pos: QPointF | None = None
        self._touch_moved = False
        self._touch_last_tap_at = 0.0
        self._touch_last_tap_pos: QPointF | None = None
        self._touch_double_tap_interval = max(
            0.30, min(0.70, QApplication.doubleClickInterval() / 1000.0)
        )
        self._touch_pinch_start_distance = 0.0
        self._touch_pinch_start_zoom = 1.0
        self._touch_move_threshold = 10.0
        self._touch_double_tap_distance = 48.0

        self.setAttribute(Qt.WidgetAttribute.WA_AcceptTouchEvents, True)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setMinimumSize(160, 90)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        self.setStyleSheet("background:#000; color:#8a949c; border:1px solid #252a2e;")
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        self._badge = QLabel(self)
        self._badge.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self._badge.setStyleSheet("background:rgba(0,0,0,185); color:#f2f2f2;"
                                  "padding:3px 7px; border:0; border-radius:3px;")
        self._badge.move(7, 7)
        self._badge.raise_()

        self._audio_button = QToolButton(self)
        self._audio_button.setCheckable(True)
        self._audio_button.setChecked(True)
        self._audio_button.setText("AUDIO")
        self._audio_button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
        self._audio_button.setFixedSize(58, 25)
        self._audio_button.setStyleSheet(
            "QToolButton { background:rgba(0,0,0,190); color:#ffffff; "
            "border:1px solid rgba(255,255,255,90); border-radius:3px; font-size:10px; "
            "font-weight:600; } QToolButton:checked { color:#8ee6a0; }"
        )
        self._audio_button.toggled.connect(self._on_audio_button_toggled)
        self._audio_button.raise_()
        self._update_audio_tooltip()
        self.set_state(self._state)

    @property
    def zoom(self) -> float:
        return self._zoom

    @property
    def audio_enabled(self) -> bool:
        return self._audio_enabled

    def _update_audio_tooltip(self) -> None:
        state = "attivo" if self._audio_enabled else "mutato"
        if self._audio_track_present:
            detail = "Traccia audio RTSP rilevata"
        else:
            detail = "Nessuna traccia audio RTSP rilevata (il controllo resta pronto per un microfono futuro)"
        self._audio_button.setToolTip(f"CH{self.idx + 1}: audio {state}. {detail}.")

    def _on_audio_button_toggled(self, enabled: bool) -> None:
        self._audio_enabled = bool(enabled)
        self._audio_button.setText("AUDIO" if enabled else "MUTO")
        self._update_audio_tooltip()
        self.audioToggled.emit(self.idx, self._audio_enabled)

    def set_audio_output_available(self, available: bool) -> None:
        self._audio_button.setEnabled(bool(available))
        if not available:
            self._audio_button.setToolTip("Nessun dispositivo audio di uscita disponibile sul sistema.")
        else:
            self._update_audio_tooltip()

    def set_audio_track_present(self, present: bool, detail: str = "") -> None:
        self._audio_track_present = bool(present)
        self._update_audio_tooltip()
        if present:
            log.info("CH%d: audio disponibile (%s)", self.idx + 1, detail or "traccia RTSP")

    def set_state(self, text: str) -> None:
        self._state = text
        self._badge.setText(f"CH{self.idx + 1}  ·  {text}")
        self._badge.adjustSize()
        if text != STATUS_LIVE:
            self._frame = None
            self.setPixmap(QPixmap())
            self.setText(text)
            self._zoom = 1.0
            self._center_x = self._center_y = 0.0
            self._update_zoom_cursor()
        elif self.pixmap().isNull():
            self.setText("Attesa video...")

    def set_display_mode(self, mode: str) -> None:
        if mode not in ("fill", "adapt", "stretch"):
            return
        if mode != self._display_mode:
            self._display_mode = mode
            self._render_frame()

    def show_frame(self, frame, seq: int) -> None:
        if frame is None:
            return
        old_shape = self._frame.shape[:2] if self._frame is not None else None
        self._frame = frame.copy()
        self.last_seq = seq
        if old_shape != self._frame.shape[:2]:
            h, w = self._frame.shape[:2]
            self._zoom = 1.0
            self._center_x, self._center_y = w / 2.0, h / 2.0
            self.zoomChanged.emit(self.idx, self._zoom)
        elif self._center_x == 0.0 and self._center_y == 0.0:
            h, w = self._frame.shape[:2]
            self._center_x, self._center_y = w / 2.0, h / 2.0
        self._render_frame()

    def _content_size(self) -> tuple[int, int]:
        rect = self.contentsRect()
        return max(1, rect.width()), max(1, rect.height())

    def _base_crop_size(self, width: int, height: int,
                        target_w: int, target_h: int) -> tuple[float, float]:
        if self._display_mode != "fill":
            return float(width), float(height)
        target_ratio = target_w / max(1, target_h)
        source_ratio = width / max(1, height)
        if source_ratio > target_ratio:
            return float(height * target_ratio), float(height)
        return float(width), float(width / target_ratio)

    def _crop_rect(self, zoom: float | None = None):
        if self._frame is None:
            return 0.0, 0.0, 1.0, 1.0
        h, w = self._frame.shape[:2]
        tw, th = self._content_size()
        z = self._zoom if zoom is None else zoom
        base_w, base_h = self._base_crop_size(w, h, tw, th)
        crop_w = min(float(w), max(1.0, base_w / z))
        crop_h = min(float(h), max(1.0, base_h / z))
        min_cx, max_cx = crop_w / 2.0, w - crop_w / 2.0
        min_cy, max_cy = crop_h / 2.0, h - crop_h / 2.0
        cx = min(max(self._center_x or w / 2.0, min_cx), max(min_cx, max_cx))
        cy = min(max(self._center_y or h / 2.0, min_cy), max(min_cy, max_cy))
        return cx - crop_w / 2.0, cy - crop_h / 2.0, crop_w, crop_h

    @staticmethod
    def _resize_interpolation(src_w: int, src_h: int,
                              dst_w: int, dst_h: int) -> int:
        if dst_w < src_w or dst_h < src_h:
            return cv2.INTER_AREA
        return cv2.INTER_LINEAR

    def _render_frame(self) -> None:
        if self._frame is None:
            return
        target_w, target_h = self._content_size()
        if target_w < 2 or target_h < 2:
            return
        h, w = self._frame.shape[:2]
        x, y, crop_w, crop_h = self._crop_rect()
        x0 = max(0, min(w - 1, int(round(x))))
        y0 = max(0, min(h - 1, int(round(y))))
        x1 = max(x0 + 1, min(w, int(round(x + crop_w))))
        y1 = max(y0 + 1, min(h, int(round(y + crop_h))))
        crop = self._frame[y0:y1, x0:x1]
        if crop.size == 0:
            return

        if self._display_mode == "adapt":
            scale = min(target_w / crop.shape[1], target_h / crop.shape[0])
            out_w = max(1, min(target_w, int(round(crop.shape[1] * scale))))
            out_h = max(1, min(target_h, int(round(crop.shape[0] * scale))))
            resized = cv2.resize(crop, (out_w, out_h),
                                 interpolation=self._resize_interpolation(
                                     crop.shape[1], crop.shape[0], out_w, out_h))
            output = np.zeros((target_h, target_w, 3), dtype=resized.dtype)
            ox, oy = (target_w - out_w) // 2, (target_h - out_h) // 2
            output[oy:oy + out_h, ox:ox + out_w] = resized
        else:
            output = cv2.resize(
                crop, (target_w, target_h),
                interpolation=self._resize_interpolation(
                    crop.shape[1], crop.shape[0], target_w, target_h),
            )

        image = QImage(output.data, target_w, target_h, output.strides[0],
                       QImage.Format.Format_BGR888).copy()
        self.setText("")
        self.setPixmap(QPixmap.fromImage(image))
        self._badge.raise_()
        self._audio_button.raise_()
        self._update_zoom_cursor()

    def _set_zoom_at(self, new_zoom: float, pos) -> None:
        if self._frame is None:
            return
        h, w = self._frame.shape[:2]
        rect = self.contentsRect()
        tw, th = max(1, rect.width()), max(1, rect.height())
        fx = min(1.0, max(0.0, (float(pos.x()) - rect.x()) / tw))
        fy = min(1.0, max(0.0, (float(pos.y()) - rect.y()) / th))
        old_x, old_y, old_w, old_h = self._crop_rect()
        anchor_x = old_x + fx * old_w
        anchor_y = old_y + fy * old_h

        base_w, base_h = self._base_crop_size(w, h, tw, th)
        new_w = min(float(w), max(1.0, base_w / new_zoom))
        new_h = min(float(h), max(1.0, base_h / new_zoom))
        self._zoom = new_zoom
        if new_zoom <= 1.001:
            self._center_x, self._center_y = w / 2.0, h / 2.0
        else:
            self._center_x = anchor_x + (0.5 - fx) * new_w
            self._center_y = anchor_y + (0.5 - fy) * new_h
        self._clamp_center(new_w, new_h)
        self._render_frame()
        self.zoomChanged.emit(self.idx, self._zoom)

    def _clamp_center(self, crop_w: float | None = None,
                      crop_h: float | None = None) -> None:
        if self._frame is None:
            return
        h, w = self._frame.shape[:2]
        if crop_w is None or crop_h is None:
            _, _, crop_w, crop_h = self._crop_rect()
        self._center_x = min(max(self._center_x, crop_w / 2.0), w - crop_w / 2.0)
        self._center_y = min(max(self._center_y, crop_h / 2.0), h - crop_h / 2.0)

    def reset_zoom(self) -> None:
        if self._frame is None:
            self._zoom = 1.0
            return
        h, w = self._frame.shape[:2]
        self._zoom = 1.0
        self._center_x, self._center_y = w / 2.0, h / 2.0
        self._dragging = False
        self._render_frame()
        self.zoomChanged.emit(self.idx, self._zoom)

    def _update_zoom_cursor(self) -> None:
        if self._dragging:
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
        elif self._zoom > 1.001:
            self.setCursor(Qt.CursorShape.OpenHandCursor)
        else:
            self.unsetCursor()

    def _pan_by_pixels(self, dx: float, dy: float) -> None:
        if self._frame is None or self._zoom <= 1.001:
            return
        tw, th = self._content_size()
        _, _, crop_w, crop_h = self._crop_rect()
        self._center_x -= float(dx) * crop_w / max(1, tw)
        self._center_y -= float(dy) * crop_h / max(1, th)
        self._clamp_center(crop_w, crop_h)
        self._render_frame()

    @staticmethod
    def _touch_distance(first: QPointF, second: QPointF) -> float:
        dx = first.x() - second.x()
        dy = first.y() - second.y()
        return (dx * dx + dy * dy) ** 0.5

    @staticmethod
    def _touch_center(first: QPointF, second: QPointF) -> QPointF:
        return QPointF((first.x() + second.x()) / 2.0,
                       (first.y() + second.y()) / 2.0)

    def _begin_touch_pinch(self, points) -> None:
        first, second = points[0].position(), points[1].position()
        self._touch_mode = "pinch"
        self._touch_moved = True
        self._touch_pinch_start_distance = max(1.0, self._touch_distance(first, second))
        self._touch_pinch_start_zoom = self._zoom
        self._touch_last_tap_at = 0.0
        self._dragging = False
        self._update_zoom_cursor()

    def _apply_touch_pinch(self, points) -> None:
        if len(points) < 2 or self._touch_pinch_start_distance <= 0.0:
            return
        first, second = points[0].position(), points[1].position()
        distance = self._touch_distance(first, second)
        target_zoom = self._touch_pinch_start_zoom * (
            distance / self._touch_pinch_start_distance
        )
        target_zoom = min(8.0, max(1.0, target_zoom))
        self._set_zoom_at(target_zoom, self._touch_center(first, second))

    def _register_touch_tap(self, position: QPointF) -> None:
        now = time.monotonic()
        previous = self._touch_last_tap_pos
        is_double_tap = (
            previous is not None
            and now - self._touch_last_tap_at <= self._touch_double_tap_interval
            and self._touch_distance(previous, position) <= self._touch_double_tap_distance
        )
        if is_double_tap:
            self._touch_last_tap_at = 0.0
            self._touch_last_tap_pos = None
            self.doubleClicked.emit(self.idx)
            return
        self._touch_last_tap_at = now
        self._touch_last_tap_pos = QPointF(position)

    def _handle_touch_event(self, event) -> bool:
        event_type = event.type()
        points = list(event.points())

        if event_type == QEvent.Type.TouchCancel:
            self._touch_mode = None
            self._touch_start_pos = None
            self._touch_last_pos = None
            self._touch_pinch_start_distance = 0.0
            self._dragging = False
            self._last_pan_pos = None
            self._update_zoom_cursor()
            event.accept()
            return True

        if event_type == QEvent.Type.TouchBegin:
            if len(points) >= 2:
                self._begin_touch_pinch(points)
            elif points:
                position = QPointF(points[0].position())
                self._touch_mode = "single"
                self._touch_start_pos = position
                self._touch_last_pos = position
                self._touch_moved = False
                self._dragging = False
                self._last_pan_pos = None
            event.accept()
            return True

        if event_type == QEvent.Type.TouchUpdate:
            if len(points) >= 2:
                if self._touch_mode != "pinch":
                    self._begin_touch_pinch(points)
                self._apply_touch_pinch(points)
            elif points:
                position = QPointF(points[0].position())
                if self._touch_mode == "pinch":
                    # Continue as a one-finger pan after one finger leaves a pinch.
                    self._touch_mode = "single"
                    self._touch_start_pos = position
                    self._touch_last_pos = position
                    self._touch_moved = True
                    self._dragging = self._zoom > 1.001
                elif self._touch_mode == "single" and self._touch_last_pos is not None:
                    start = (self._touch_start_pos if self._touch_start_pos is not None
                             else self._touch_last_pos)
                    if self._touch_distance(start, position) >= self._touch_move_threshold:
                        self._touch_moved = True
                    if self._zoom > 1.001:
                        last = self._touch_last_pos
                        dx = position.x() - last.x()
                        dy = position.y() - last.y()
                        if abs(dx) + abs(dy) > 0.0:
                            self._dragging = True
                            self._pan_by_pixels(dx, dy)
                            self._update_zoom_cursor()
                    self._touch_last_pos = position
            event.accept()
            return True

        if event_type == QEvent.Type.TouchEnd:
            if self._touch_mode == "single" and not self._touch_moved:
                position = (QPointF(points[0].position()) if points
                            else self._touch_last_pos)
                if position is not None:
                    self._register_touch_tap(position)
            self._touch_mode = None
            self._touch_start_pos = None
            self._touch_last_pos = None
            self._touch_pinch_start_distance = 0.0
            self._dragging = False
            self._update_zoom_cursor()
            event.accept()
            return True

        return False

    def event(self, event) -> bool:
        if event.type() in (
            QEvent.Type.TouchBegin,
            QEvent.Type.TouchUpdate,
            QEvent.Type.TouchEnd,
            QEvent.Type.TouchCancel,
        ):
            return self._handle_touch_event(event)
        return super().event(event)

    def wheelEvent(self, event) -> None:
        if self._frame is None:
            event.ignore()
            return
        delta = event.angleDelta().y()
        if not delta:
            event.ignore()
            return
        steps = delta / 120.0
        new_zoom = min(8.0, max(1.0, self._zoom * (1.18 ** steps)))
        if abs(new_zoom - self._zoom) > 0.0001:
            self._set_zoom_at(new_zoom, event.position())
        event.accept()

    def mousePressEvent(self, event) -> None:
        if (event.button() == Qt.MouseButton.LeftButton and self._zoom > 1.001
                and self._frame is not None):
            self._dragging = True
            self._last_pan_pos = (float(event.position().x()), float(event.position().y()))
            self._update_zoom_cursor()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if self._dragging and self._last_pan_pos is not None and self._frame is not None:
            px, py = float(event.position().x()), float(event.position().y())
            dx, dy = px - self._last_pan_pos[0], py - self._last_pan_pos[1]
            self._last_pan_pos = (px, py)
            self._pan_by_pixels(dx, dy)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self._dragging:
            self._dragging = False
            self._last_pan_pos = None
            self._update_zoom_cursor()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.doubleClicked.emit(self.idx)
            event.accept()
            return
        super().mouseDoubleClickEvent(event)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._badge.move(7, 7)
        self._audio_button.move(
            max(7, self.width() - self._audio_button.width() - 7),
            max(7, self.height() - self._audio_button.height() - 7),
        )
        self._audio_button.raise_()
        self._render_frame()


# --------------------------------------------------------------------------- #
# Persistenza delle credenziali: portachiavi nativo e fallback cifrato locale.
# --------------------------------------------------------------------------- #
PASSWORD_FILENAME = ".pass.txt"
PASSWORD_FORMAT_V1 = "xvr-viewer-password-v1"
PASSWORD_FORMAT = "xvr-viewer-password-v2"
PASSWORD_KEYRING_SERVICE_V1 = "XVRViewer.PasswordFile.v1"
PASSWORD_KEYRING_SERVICE = "XVRViewer.PasswordFile.v2"
PASSWORD_AAD_V1 = b"XVRViewer/.pass.txt/v1"
PASSWORD_AAD = b"XVRViewer/.pass.txt/v2"
MACHINE_KDF_ITERATIONS = 600_000


class PasswordStoreError(RuntimeError):
    """Eccezione generata in caso di errore nella persistenza delle credenziali."""


def _application_directory() -> Path:
    """Restituisce la directory di distribuzione dello script o dell'applicazione."""
    if getattr(sys, "frozen", False):
        executable = Path(sys.executable).absolute()
        for parent in executable.parents:
            if parent.name.lower().endswith(".app"):
                return parent.parent
        return executable.parent
    return Path(__file__).absolute().parent


def _password_file_path() -> Path:
    return _application_directory() / PASSWORD_FILENAME


def _password_keyring_account() -> str:
    location = str(_application_directory().resolve()).encode("utf-8", "surrogatepass")
    return "install-" + hashlib.sha256(location).hexdigest()[:32]


def _backend_is_os_secure(backend) -> bool:
    """Accetta solo backend nativi: Windows Vault, macOS Keychain, Secret Service/KWallet."""
    module = type(backend).__module__
    try:
        if float(backend.priority) <= 0:
            return False
    except Exception:
        return False

    if module == "keyring.backends.chainer":
        children = getattr(backend, "backends", ())
        return bool(children) and all(_backend_is_os_secure(child) for child in children)

    if sys.platform == "win32":
        allowed = ("keyring.backends.Windows",)
    elif sys.platform == "darwin":
        allowed = ("keyring.backends.macOS",)
    elif sys.platform.startswith("linux"):
        allowed = ("keyring.backends.SecretService", "keyring.backends.kwallet")
    else:
        allowed = ()
    return any(module == prefix or module.startswith(prefix + ".") for prefix in allowed)


def _get_password_master_key(create: bool, service: str = PASSWORD_KEYRING_SERVICE) -> bytes | None:
    if _keyring is None:
        raise PasswordStoreError("Libreria keyring non disponibile.")
    try:
        backend = _keyring.get_keyring()
    except Exception as exc:
        raise PasswordStoreError("Portachiavi del sistema non disponibile.") from exc
    if not _backend_is_os_secure(backend):
        raise PasswordStoreError("Nessun backend nativo sicuro disponibile.")

    account = _password_keyring_account()
    encoded = _keyring.get_password(service, account)
    if encoded is None:
        if not create:
            return None
        raw = secrets.token_bytes(32)
        _keyring.set_password(
            service,
            account,
            base64.urlsafe_b64encode(raw).decode("ascii"),
        )
        encoded = _keyring.get_password(service, account)
        if not encoded:
            raise PasswordStoreError("Il portachiavi non ha confermato il salvataggio della chiave.")

    try:
        raw = base64.b64decode(encoded.encode("ascii"), altchars=b"-_", validate=True)
    except Exception as exc:
        raise PasswordStoreError("Chiave nel portachiavi danneggiata.") from exc
    if len(raw) != 32:
        raise PasswordStoreError("Lunghezza della chiave nel portachiavi non valida.")
    return raw


def _machine_identifier() -> bytes:
    """Ottiene un identificatore stabile del sistema (non è un segreto crittografico)."""
    identifier = ""
    try:
        if sys.platform == "win32":
            import winreg
            access = winreg.KEY_READ | getattr(winreg, "KEY_WOW64_64KEY", 0)
            with winreg.OpenKey(
                winreg.HKEY_LOCAL_MACHINE,
                r"SOFTWARE\Microsoft\Cryptography",
                0,
                access,
            ) as key:
                identifier, _ = winreg.QueryValueEx(key, "MachineGuid")
        elif sys.platform == "darwin":
            result = subprocess.run(
                ["/usr/sbin/ioreg", "-rd1", "-c", "IOPlatformExpertDevice"],
                capture_output=True,
                text=True,
                timeout=3,
                check=False,
            )
            match = re.search(r'"IOPlatformUUID"\s*=\s*"([^"]+)"', result.stdout or "")
            if match:
                identifier = match.group(1)
        elif sys.platform.startswith("linux"):
            for candidate in (Path("/etc/machine-id"), Path("/var/lib/dbus/machine-id")):
                try:
                    candidate_value = candidate.read_text(encoding="ascii").strip()
                except OSError:
                    continue
                if len(candidate_value) >= 16:
                    identifier = candidate_value
                    break
    except Exception as exc:
        log.debug("Identificatore macchina primario non disponibile: %s", type(exc).__name__)

    if not identifier:
        # Fallback basato sull'identità locale del sistema e su una KDF con salt.
        try:
            mac = f"{uuid.getnode():012x}"
        except Exception:
            mac = "no-mac"
        try:
            user_name = getpass.getuser()
        except Exception:
            user_name = "unknown-user"
        identifier = "|".join((platform.node(), user_name, mac))

    try:
        user_name = getpass.getuser()
    except Exception:
        user_name = "unknown-user"
    material = "XVRViewer-machine-bound-v1\0" + sys.platform + "\0" + str(identifier) + "\0" + user_name
    return material.encode("utf-8", "surrogatepass")


def _derive_password_file_key(master_key: bytes, salt: bytes) -> bytes:
    if HKDF is None or hashes is None:
        raise PasswordStoreError("Modulo cryptography non disponibile.")
    return HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        info=b"XVRViewer password-file encryption v1",
    ).derive(master_key)


def _derive_machine_fallback_key(salt: bytes) -> bytes:
    """Deriva una chiave con salt casuale e un fattore specifico del sistema locale."""
    if len(salt) != 16:
        raise PasswordStoreError("Salt macchina non valido.")
    return hashlib.pbkdf2_hmac(
        "sha256",
        _machine_identifier(),
        salt,
        MACHINE_KDF_ITERATIONS,
        dklen=32,
    )


def _load_saved_password(host: str, port: int, user: str) -> tuple[str | None, str | None, bool]:
    """Ritorna (password, messaggio, file_esistente), senza esporre il segreto."""
    path = _password_file_path()
    if not path.is_file():
        return None, None, False

    try:
        if path.stat().st_size > 64 * 1024:
            raise ValueError("file troppo grande")
        record = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(record, dict):
            raise ValueError("record non valido")
        file_format = record.get("format")
        if file_format not in (PASSWORD_FORMAT_V1, PASSWORD_FORMAT):
            raise ValueError("formato/versione non riconosciuti")

        salt = base64.b64decode(record["salt"], validate=True)
        nonce = base64.b64decode(record["nonce"], validate=True)
        ciphertext = base64.b64decode(record["ciphertext"], validate=True)
        if len(salt) != 16 or len(nonce) != 12 or len(ciphertext) < 16:
            raise ValueError("campi crittografici non validi")
        if AESGCM is None:
            raise PasswordStoreError("Modulo cryptography non disponibile.")

        key_source = record.get("key_source", "os-keyring" if file_format == PASSWORD_FORMAT_V1 else "")
        if key_source == "os-keyring":
            legacy_service = PASSWORD_KEYRING_SERVICE_V1 if file_format == PASSWORD_FORMAT_V1 else PASSWORD_KEYRING_SERVICE
            master_key = _get_password_master_key(create=False, service=legacy_service)
            if master_key is None:
                return None, (
                    "È presente .pass.txt ma la chiave non è nel portachiavi di questo utente. "
                    "Reinserisci la password e premi Connetti per salvare nuovamente."
                ), True
            key = _derive_password_file_key(master_key, salt)
        elif key_source == "machine-bound":
            if int(record.get("iterations", -1)) != MACHINE_KDF_ITERATIONS:
                raise ValueError("parametri PBKDF2 non riconosciuti")
            key = _derive_machine_fallback_key(salt)
        else:
            raise ValueError("metodo di protezione non riconosciuto")

        aad = PASSWORD_AAD_V1 if file_format == PASSWORD_FORMAT_V1 else PASSWORD_AAD
        plaintext = AESGCM(key).decrypt(nonce, ciphertext, aad)
        payload = json.loads(plaintext.decode("utf-8"))
        if not isinstance(payload, dict):
            raise ValueError("contenuto cifrato non valido")
        same_target = (
            str(payload.get("host", "")).strip().casefold() == host.strip().casefold()
            and int(payload.get("port", -1)) == int(port)
            and str(payload.get("user", "")) == user
        )
        if not same_target:
            return None, (
                ".pass.txt appartiene a un altro host/porta/utente. "
                "Inserisci la password corretta per aggiornare il file."
            ), True
        password = payload.get("password")
        if not isinstance(password, str):
            raise ValueError("password non valida nel contenuto cifrato")
        return password, None, True
    except PasswordStoreError as exc:
        return None, str(exc), True
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError, InvalidTag) as exc:
        log.warning("File password non leggibile o autenticazione crittografica fallita: %s",
                    type(exc).__name__)
        return None, (
            ".pass.txt non è leggibile o non corrisponde a questo computer. "
            "Reinserisci la password e seleziona Ricorda password per rigenerarlo."
        ), True
    except Exception as exc:
        log.warning("Errore recupero password salvata: %s", type(exc).__name__)
        return None, (
            "Non riesco ad accedere alla protezione salvata. "
            "Reinserisci la password e seleziona Ricorda password per rigenerarla."
        ), True


def _save_password_file(host: str, port: int, user: str, password: str) -> tuple[Path, str]:
    """Memorizza il ciphertext usando il vault nativo o il fallback PBKDF2 locale."""
    if AESGCM is None:
        raise PasswordStoreError("Il pacchetto cryptography è necessario per cifrare .pass.txt.")

    salt = secrets.token_bytes(16)
    nonce = secrets.token_bytes(12)
    key_source = "machine-bound"
    key_method = "PBKDF2-HMAC-SHA256"
    iterations = MACHINE_KDF_ITERATIONS

    # Il portachiavi nativo è prioritario; il fallback mantiene disponibile il salvataggio.
    if _keyring is not None and HKDF is not None and hashes is not None:
        try:
            master_key = _get_password_master_key(create=True)
            if master_key is not None:
                key = _derive_password_file_key(master_key, salt)
                key_source = "os-keyring"
                key_method = "HKDF-SHA256"
                iterations = None
            else:
                key = _derive_machine_fallback_key(salt)
        except Exception as exc:
            log.warning("Portachiavi OS non disponibile, uso fallback legato al PC (%s)",
                        type(exc).__name__)
            key = _derive_machine_fallback_key(salt)
    else:
        key = _derive_machine_fallback_key(salt)

    payload = json.dumps(
        {"host": host.strip(), "port": int(port), "user": user, "password": password},
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")
    ciphertext = AESGCM(key).encrypt(nonce, payload, PASSWORD_AAD)
    record = {
        "format": PASSWORD_FORMAT,
        "cipher": "AES-256-GCM",
        "key_source": key_source,
        "kdf": key_method,
        "salt": base64.b64encode(salt).decode("ascii"),
        "nonce": base64.b64encode(nonce).decode("ascii"),
        "ciphertext": base64.b64encode(ciphertext).decode("ascii"),
    }
    if iterations is not None:
        record["iterations"] = iterations

    path = _password_file_path()
    temp_path = path.with_name(path.name + "." + secrets.token_hex(8) + ".tmp")
    fd = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(str(temp_path), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
            fd = None
            stream.write(json.dumps(record, indent=2) + "\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp_path, path)
        if os.name == "posix":
            os.chmod(path, 0o600)
        return path, key_source
    except Exception:
        if fd is not None:
            os.close(fd)
        try:
            temp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def _remove_password_file() -> None:
    """Elimina il file cifrato e l'eventuale voce associata nel portachiavi."""
    path = _password_file_path()
    try:
        path.unlink(missing_ok=True)
    except OSError as exc:
        raise PasswordStoreError(f"Non riesco a eliminare {PASSWORD_FILENAME}: {exc}") from exc
    if _keyring is not None:
        for service in (PASSWORD_KEYRING_SERVICE, PASSWORD_KEYRING_SERVICE_V1):
            try:
                _keyring.delete_password(service, _password_keyring_account())
            except Exception:
                log.debug("Chiave residua nel portachiavi non eliminata.", exc_info=True)


class LoginDialog(QDialog):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("XVR Viewer - Accesso")
        self.setMinimumWidth(520)
        self._cfg = QSettings("xvr-viewer", "xvr-viewer")   # memorizza solo parametri non sensibili
        self._probe: ProbeThread | None = None
        self._sweep: SweepThread | None = None

        self.host = QLineEdit(self._cfg.value("host", "192.168.1.99"))
        self.port = QSpinBox()
        self.port.setRange(1, 65535)
        self.port.setValue(int(self._cfg.value("port", 554)))
        self.user = QLineEdit(self._cfg.value("user", "admin"))
        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        self.password.setPlaceholderText("Password")
        self.show_pw = QCheckBox("Mostra")
        self.show_pw.toggled.connect(lambda on: self.password.setEchoMode(
            QLineEdit.EchoMode.Normal if on else QLineEdit.EchoMode.Password))
        self.remember_password = QCheckBox("Ricorda password su questo computer")
        self.remember_password.setObjectName("rememberPasswordCheckBox")
        self.remember_password.setVisible(True)
        self.remember_password.setStyleSheet("font-weight:600; padding-top:4px; padding-bottom:4px;")
        self.remember_password.setToolTip(
            "Cifra la password in .pass.txt con AES-256-GCM. Preferisce il portachiavi "
            "del sistema; se non disponibile usa una chiave derivata e saltata, legata "
            "all'utente e al computer."
        )
        self.remember_password.setEnabled(AESGCM is not None)
        if AESGCM is None:
            self.remember_password.setToolTip(
                "Installare cryptography per abilitare la cifratura della password."
            )
        self._saved_password_loaded = False
        self._password_file_present = False
        self._credential_notice: str | None = None

        saved_password, self._credential_notice, self._password_file_present = _load_saved_password(
            self.host.text().strip(), self.port.value(), self.user.text()
        )
        if saved_password is not None:
            self.password.setText(saved_password)
            self.remember_password.setChecked(True)
            self._saved_password_loaded = True
        elif self._password_file_present:
            self.remember_password.setChecked(True)

        self.preset = QComboBox()
        self.preset.addItems(PRESETS)
        self.template = QLineEdit()
        self.template.setToolTip("Placeholder: {hs} {ch} {ch0} {sub} {stream} {hik} {user} {pw}")

        first_preset = next(iter(PRESETS))
        if not self._cfg.value("herospeed_default_applied", False, type=bool):
            saved_preset = first_preset
            self._cfg.setValue("herospeed_default_applied", True)
        else:
            saved_preset = self._cfg.value("preset", first_preset)
            if saved_preset not in PRESETS:
                saved_preset = first_preset

        self.preset.setCurrentText(saved_preset)
        self.template.setText(self._cfg.value("template", "") if saved_preset == "Personalizzato"
                              else PRESETS[saved_preset])
        self.preset.currentTextChanged.connect(self._on_preset)

        self.channels = QSpinBox()
        self.channels.setRange(1, 16)
        self.channels.setValue(int(self._cfg.value("channels", 4)))

        self.btn_test = QPushButton("Verifica URL/credenziali (canale 1, substream)")
        self.btn_test.clicked.connect(self._run_probe)
        self.btn_sweep = QPushButton("Rileva automaticamente (prova i preset uno alla volta)")
        self.btn_sweep.clicked.connect(self._run_sweep)
        self.log_box = QPlainTextEdit()
        self.log_box.setReadOnly(True)
        self.log_box.setMaximumHeight(130)
        self.log_box.setVisible(False)
        self.result = QLabel("")
        self.result.setWordWrap(True)

        pw_row = QHBoxLayout()
        pw_row.addWidget(self.password, 1)
        pw_row.addWidget(self.show_pw)

        form = QFormLayout()
        form.addRow("Indirizzo XVR", self.host)
        form.addRow("Porta RTSP", self.port)
        form.addRow("Utente", self.user)
        form.addRow("Password", pw_row)
        form.addRow("Preset URL", self.preset)
        form.addRow("Path RTSP", self.template)
        form.addRow("Canali", self.channels)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok |
                                   QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Connetti")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Esci")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        note = QLabel(
            "Il test invia al massimo 2 richieste DESCRIBE e non apre alcuno stream.\n"
            "La password non viene salvata in chiaro: .pass.txt contiene solo dati cifrati. "
            "Viene usato il portachiavi del sistema quando disponibile; altrimenti una "
            "chiave derivata dal computer con PBKDF2 e salt. Eliminando .pass.txt "
            "verrà richiesta nuovamente."
        )
        note.setStyleSheet("color:#8a949c;")

        lay = QVBoxLayout(self)
        lay.addLayout(form)
        lay.addWidget(self.remember_password, 0, Qt.AlignmentFlag.AlignLeft)
        lay.addWidget(self.btn_test)
        lay.addWidget(self.btn_sweep)
        lay.addWidget(self.result)
        lay.addWidget(self.log_box)
        lay.addWidget(note)
        if self._credential_notice:
            self.result.setStyleSheet("color:#b7791f;")
            self.result.setText(self._credential_notice)
        lay.addWidget(buttons)
        self.password.setFocus()
        self.host.textChanged.connect(self._on_saved_target_changed)
        self.user.textChanged.connect(self._on_saved_target_changed)
        self.port.valueChanged.connect(self._on_saved_target_changed)

    def _on_saved_target_changed(self, *_args) -> None:
        # Le credenziali ripristinate sono vincolate a host, porta e utente.
        # Una variazione della destinazione richiede una nuova immissione.
        if self._saved_password_loaded:
            self._saved_password_loaded = False
            self.password.clear()
            self.remember_password.setChecked(False)
            message = (
                "Destinazione modificata: la password salvata era associata "
                "all'host/utente precedente. Inserisci quella corretta."
            )
            self.result.setStyleSheet("color:#b7791f;")
            self.result.setText(message)

    def _on_preset(self, name: str) -> None:
        if name != "Personalizzato":
            self.template.setText(PRESETS[name])

    def settings(self) -> Settings:
        return Settings(host=self.host.text().strip(), port=self.port.value(),
                        user=self.user.text(), password=self.password.text(),
                        template=self.template.text().strip(), channels=self.channels.value())

    def _check_template(self, s: Settings) -> str | None:
        if not s.host:
            return "Indirizzo XVR mancante."
        if not s.template:
            return "Path RTSP mancante."
        try:
            build_urls(s, 1, 0)
        except (KeyError, IndexError, ValueError) as exc:
            return f"Template non valido ({type(exc).__name__}: {exc})."
        return None

    def _run_probe(self) -> None:
        s = self.settings()
        err = self._check_template(s)
        if err:
            self._show_result(ProbeResult(False, err))
            return
        self._set_busy(True)
        self.result.setStyleSheet("color:#8a949c;")
        self.result.setText("Test in corso...")
        self._probe = ProbeThread(s, self)
        self._probe.done.connect(self._probe_done)
        self._probe.start()

    def _probe_done(self, res: ProbeResult) -> None:
        self._set_busy(False)
        self._show_result(res)

    def _set_busy(self, busy: bool) -> None:
        self.btn_test.setEnabled(not busy)
        self.btn_sweep.setEnabled(not busy)

    def _run_sweep(self) -> None:
        s = self.settings()
        if not s.host:
            self._show_result(ProbeResult(False, "Indirizzo XVR mancante."))
            return
        self._set_busy(True)
        self.log_box.clear()
        self.log_box.setVisible(True)
        self.result.setStyleSheet("color:#8a949c;")
        self.result.setText("Rilevamento in corso (puo' richiedere ~30 s)...")
        self._sweep = SweepThread(s, self)
        self._sweep.progress.connect(self.log_box.appendPlainText)
        self._sweep.finished_with.connect(self._sweep_done)
        self._sweep.start()

    def _sweep_done(self, results) -> None:
        self._set_busy(False)
        hit = next((name for name, res in results if res.ok), None)
        if hit:
            self.preset.setCurrentText(hit)
            self.template.setText(PRESETS[hit])
            self._show_result(ProbeResult(True, f"Preset valido: {hit}. Ora puoi premere Connetti.", "ok"))
        else:
            last = results[-1][1].message if results else "nessun test eseguito"
            self._show_result(ProbeResult(False, f"Nessun preset valido. Ultimo esito: {last}"))

    def _show_result(self, res: ProbeResult) -> None:
        self.result.setStyleSheet("color:#2e9e4f;" if res.ok else "color:#d64545;")
        self.result.setText(res.message)

    def accept(self) -> None:
        s = self.settings()
        err = self._check_template(s)
        if err:
            QMessageBox.warning(self, "Dati non validi", err)
            return
        if self.remember_password.isChecked():
            try:
                saved_path, key_source = _save_password_file(s.host, s.port, s.user, s.password)
                log.info("Password XVR salvata cifrata in %s (protezione: %s)",
                         saved_path.name, key_source)
                self._password_file_present = True
            except Exception as exc:
                log.error("Salvataggio password non riuscito: %s", type(exc).__name__)
                QMessageBox.warning(
                    self,
                    "Salvataggio password non disponibile",
                    "Non è stato possibile creare .pass.txt.\n\n"
                    "Verifica che la cartella accanto allo script/eseguibile sia scrivibile. "
                    "Il programma prova prima il portachiavi del sistema e, se non disponibile, "
                    "usa la protezione locale PBKDF2 + AES-GCM.\n\n"
                    "Puoi deselezionare 'Ricorda password' per continuare senza salvarla."
                )
                return
        elif self._password_file_present:
            try:
                _remove_password_file()
                self._password_file_present = False
                self._saved_password_loaded = False
                log.info("Password salvata rimossa su richiesta dell'utente")
            except PasswordStoreError as exc:
                QMessageBox.warning(self, "Impossibile rimuovere la password", str(exc))
                return

        for key, val in (("host", s.host), ("port", s.port), ("user", s.user),
                         ("preset", self.preset.currentText()),
                         ("template", s.template), ("channels", s.channels)):
            self._cfg.setValue(key, val)
        super().accept()

    def done(self, code: int) -> None:
        if self._sweep is not None:
            self._sweep.request_stop()
            self._sweep.wait(12000)
        if self._probe is not None:
            self._probe.wait(12000)
        super().done(code)


class MainWindow(QMainWindow):
    def __init__(self, s: Settings):
        super().__init__()
        self._s = s
        self.setWindowTitle(f"XVR Viewer - {s.host}")
        self.resize(1280, 760)
        self._workers: list[StreamWorker] = []
        self._tiles: list[VideoTile] = []
        self._states: dict[int, str] = {}
        self._pending: list[int] = []
        self._focus: int | None = None
        self._focus_was_fullscreen = False
        self._audio_engine = AudioOutputManager(s.channels, self)

        central = QWidget()
        grid = QGridLayout(central)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(1)
        self.setCentralWidget(central)
        self._grid = grid

        # L'orologio rimane visibile anche nella modalità di visualizzazione singola.
        self._clock_label = QLabel(central)
        self._clock_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self._clock_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._clock_label.setStyleSheet(
            "background:rgba(0,0,0,190); color:#ffffff; padding:6px 9px; "
            "border:1px solid rgba(255,255,255,70); border-radius:4px; "
            "font-size:14px; font-weight:600;"
        )
        self._clock_label.setToolTip("Data e ora locali del sistema")
        self._clock_timer = QTimer(self)
        self._clock_timer.setInterval(1000)
        self._clock_timer.timeout.connect(self._update_clock)
        self._update_clock()
        self._clock_timer.start()

        cols = 1 if s.channels == 1 else 2 if s.channels <= 4 else 3
        rows = -(-s.channels // cols)
        self._cols, self._rows = cols, rows
        for i in range(s.channels):
            tile = VideoTile(i)
            tile.doubleClicked.connect(self._toggle_focus)
            tile.zoomChanged.connect(self._on_zoom_changed)
            tile.audioToggled.connect(self._on_channel_audio_toggled)
            tile.set_audio_output_available(self._audio_engine.available)
            grid.addWidget(tile, i // cols, i % cols)
            self._tiles.append(tile)
        for r in range(rows):
            grid.setRowStretch(r, 1)
        for c in range(cols):
            grid.setColumnStretch(c, 1)
        self._position_clock()

        tb = self.addToolBar("Controlli")
        self.toolbar = tb
        tb.setMovable(False)
        tb.setFloatable(False)

        tb.addWidget(QLabel("  Stream: "))
        self.stream_combo = QComboBox()
        self.stream_combo.addItem("Mainstream", 0)
        self.stream_combo.addItem("Substream", 1)
        self.stream_combo.setCurrentIndex(0)  # Mainstream predefinito
        tb.addWidget(self.stream_combo)
        self.stream_combo.currentIndexChanged.connect(self._restart)

        tb.addSeparator()
        audio_hint = QLabel("  Audio: pulsante su ogni telecamera")
        audio_hint.setToolTip("Ogni telecamera ha il proprio comando AUDIO/MUTO in basso a destra.")
        tb.addWidget(audio_hint)

        tb.addSeparator()
        tb.addWidget(QLabel("  Visualizzazione: "))
        self.display_combo = QComboBox()
        self.display_combo.addItem("Riempi (crop)", "fill")
        self.display_combo.addItem("Adatta (proporzioni)", "adapt")
        self.display_combo.addItem("Stira", "stretch")
        self.display_combo.setCurrentIndex(0)
        tb.addWidget(self.display_combo)
        self.display_combo.currentIndexChanged.connect(self._change_display_mode)

        act_re = QAction("Riconnetti", self)
        act_re.triggered.connect(self._restart)
        tb.addAction(act_re)
        act_fs = QAction("Schermo intero", self)
        act_fs.setShortcut(QKeySequence("F11"))
        act_fs.triggered.connect(self._toggle_fullscreen)
        act_fs.setShortcutContext(Qt.ShortcutContext.ApplicationShortcut)
        tb.addAction(act_fs)
        self.addAction(act_fs)

        act_escape = QAction("Esci da zoom/schermo intero", self)
        act_escape.setShortcut(QKeySequence("Esc"))
        act_escape.setShortcutContext(Qt.ShortcutContext.ApplicationShortcut)
        act_escape.triggered.connect(self._handle_escape)
        self.addAction(act_escape)

        self._render = QTimer(self)
        self._render.setInterval(40)
        self._render.timeout.connect(self._render_frames)
        self._render.start()
        self._launcher = QTimer(self)
        self._launcher.setInterval(START_STAGGER_MS)
        self._launcher.timeout.connect(self._launch_next)

        self._start_session()

    # ---- sessione ---------------------------------------------------------
    def _sub(self) -> int:
        return int(self.stream_combo.currentData())

    def _start_session(self) -> None:
        sub = self._sub()
        self._states.clear()
        self._workers = []
        for i in range(self._s.channels):
            _, url = build_urls(self._s, i + 1, sub)
            log.info("CH%d -> %s", i + 1, safe_url(self._s, i + 1, sub))
            worker = StreamWorker(i, url, self._audio_engine.resampler_spec, self)
            worker.status.connect(self._on_status)
            worker.audio_data.connect(self._on_audio_data)
            worker.audio_track.connect(self._on_audio_track)
            worker.set_audio_enabled(self._audio_engine.available and self._tiles[i].audio_enabled)
            self._workers.append(worker)
        self._pending = list(range(len(self._workers)))
        self._launch_next()
        if self._pending:
            self._launcher.start()

    def _launch_next(self) -> None:
        if not self._pending:
            self._launcher.stop()
            return
        self._workers[self._pending.pop(0)].start()
        if not self._pending:
            self._launcher.stop()

    def _stop_session(self) -> None:
        self._launcher.stop()
        self._pending.clear()
        for worker in self._workers:
            worker.request_stop()

        # La terminazione è cooperativa: i timeout di I/O delimitano l'attesa e
        # si evita terminate(), che potrebbe interrompere FFmpeg in una sezione critica.
        wait_ms = OPEN_TIMEOUT_MS + READ_TIMEOUT_MS + 3000
        for worker in self._workers:
            if worker.isRunning() and not worker.wait(wait_ms):
                log.critical("CH%d: worker ancora attivo dopo %d ms; attendo chiusura sicura",
                             worker.idx + 1, wait_ms)
                worker.wait()
        self._workers.clear()
        for tile in self._tiles:
            tile.set_state("In attesa")
            tile.last_seq = -1

    def _restart(self, *_args) -> None:
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            self._audio_engine.stop()
            self._stop_session()
            self._start_session()
        finally:
            QApplication.restoreOverrideCursor()

    def _change_display_mode(self, *_args) -> None:
        mode = self.display_combo.currentData()
        for tile in self._tiles:
            tile.set_display_mode(mode)

    # ---- callback ---------------------------------------------------------
    def _on_audio_data(self, idx: int, pcm: bytes) -> None:
        self._audio_engine.feed(idx, pcm)

    def _on_audio_track(self, idx: int, present: bool, detail: str) -> None:
        if 0 <= idx < len(self._tiles):
            self._tiles[idx].set_audio_track_present(present, detail)
            if not present:
                self._audio_engine.flush(idx)

    def _on_channel_audio_toggled(self, idx: int, enabled: bool) -> None:
        self._audio_engine.set_enabled(idx, enabled)
        if 0 <= idx < len(self._workers):
            self._workers[idx].set_audio_enabled(enabled and self._audio_engine.available)
        log.info("CH%d: audio %s", idx + 1, "abilitato" if enabled else "mutato")

    def _on_status(self, idx: int, text: str) -> None:
        if idx >= len(self._tiles):
            return
        self._states[idx] = text
        self._tiles[idx].set_state(text)
        live = sum(1 for value in self._states.values() if value == STATUS_LIVE)
        self.statusBar().showMessage(f"Canali live: {live}/{self._s.channels}")

    def _on_zoom_changed(self, idx: int, zoom: float) -> None:
        if self._focus == idx:
            self.statusBar().showMessage(f"CH{idx + 1} · Zoom {zoom:.1f}x · Esc per uscire")

    def _render_frames(self) -> None:
        for worker, tile in zip(self._workers, self._tiles):
            if not tile.isVisible():
                continue
            frame, seq = worker.latest()
            if frame is not None and seq != tile.last_seq:
                tile.show_frame(frame, seq)

    def _update_clock(self) -> None:
        # Converte l'ora di sistema nel fuso orario locale configurato sul dispositivo.
        self._clock_label.setText(datetime.datetime.now().astimezone().strftime("%d/%m/%Y  %H:%M:%S"))
        self._position_clock()

    def _position_clock(self) -> None:
        if not hasattr(self, "_clock_label") or self.centralWidget() is None:
            return
        self._clock_label.adjustSize()
        area = self.centralWidget().rect()
        x = max(8, area.width() - self._clock_label.width() - 12)
        self._clock_label.move(x, 8)
        self._clock_label.raise_()

    def _update_chrome(self) -> None:
        focused = self._focus is not None
        self.toolbar.setVisible(not focused)
        self.statusBar().setVisible(not focused)
        self._position_clock()

    def _toggle_focus(self, idx: int) -> None:
        if idx < 0 or idx >= len(self._tiles):
            return
        if self._focus is not None:
            # La transizione viene differita fino al completamento dell'evento Qt corrente.
            QTimer.singleShot(0, lambda: self._exit_focus(force_normal=False))
            return

        # Conserva lo stato fullscreen precedente alla modalità di focus.
        self._focus_was_fullscreen = self.isFullScreen()
        self._focus = idx
        # Rimuove le tile dalla griglia e assegna alla tile selezionata l'intera area.
        for tile in self._tiles:
            self._grid.removeWidget(tile)
            tile.setVisible(tile.idx == idx)
        self._grid.addWidget(self._tiles[idx], 0, 0, self._rows, self._cols)

        self._update_chrome()
        self._grid.invalidate()
        self._grid.activate()
        self.centralWidget().updateGeometry()
        self._tiles[idx].setFocus(Qt.FocusReason.MouseFocusReason)
        self._tiles[idx].updateGeometry()

        # Differisce la richiesta di fullscreen per consentire al window manager
        # e al layout di completare la transizione avviata dal doppio click.
        QTimer.singleShot(0, self._request_focus_fullscreen)

    def _request_focus_fullscreen(self) -> None:
        if self._focus is None:
            return
        self._grid.invalidate()
        self._grid.activate()
        self.showFullScreen()  # applica il fullscreen dopo l'aggiornamento del layout
        self._tiles[self._focus].updateGeometry()
        self._position_clock()

    def _exit_focus(self, force_normal: bool) -> None:
        # Ripristina geometria, visibilità e ordine delle tile della griglia.
        for tile in self._tiles:
            self._grid.removeWidget(tile)
            tile.reset_zoom()
            tile.setVisible(True)
        for i, tile in enumerate(self._tiles):
            self._grid.addWidget(tile, i // self._cols, i % self._cols)
        self._focus = None
        self._grid.invalidate()
        self._grid.activate()
        if force_normal or not self._focus_was_fullscreen:
            self.showNormal()
        else:
            self.showFullScreen()
        self._update_chrome()
        self.statusBar().showMessage(f"Canali live: {sum(v == STATUS_LIVE for v in self._states.values())}/"
                                     f"{self._s.channels}")

    def _toggle_fullscreen(self, *_args) -> None:
        if self.isFullScreen():
            self.showNormal()
        else:
            self.showFullScreen()
        self._update_chrome()

    def _handle_escape(self, *_args) -> None:
        if self._focus is not None:
            tile = self._tiles[self._focus]
            if tile.zoom > 1.001:
                tile.reset_zoom()
            else:
                self._exit_focus(force_normal=True)
            return

        zoomed = [tile for tile in self._tiles if tile.zoom > 1.001]
        if zoomed:
            for tile in zoomed:
                tile.reset_zoom()
        elif self.isFullScreen():
            self.showNormal()
            self._update_chrome()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._position_clock()

    def closeEvent(self, event) -> None:
        self._render.stop()
        self._clock_timer.stop()
        self._stop_session()
        self._audio_engine.stop()
        super().closeEvent(event)



def _log_directory() -> Path:
    """Directory log scrivibile e coerente con ciascun sistema operativo."""
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA")
        return (Path(base) if base else Path.home() / "AppData" / "Local") / "XVRViewer" / "Logs"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Logs" / "XVRViewer"
    state_home = os.environ.get("XDG_STATE_HOME")
    base = Path(state_home) if state_home else Path.home() / ".local" / "state"
    return base / "xvr-viewer" / "logs"


def _configure_logging() -> Path | None:
    """Log su file anche nelle build GUI senza console (--windowed / -w)."""
    handlers: list[logging.Handler] = []
    if sys.stderr is not None:
        handlers.append(logging.StreamHandler(sys.stderr))

    log_file: Path | None = None
    try:
        directory = _log_directory()
        directory.mkdir(parents=True, exist_ok=True)
        log_file = directory / "xvr-viewer.log"
        handlers.append(RotatingFileHandler(
            log_file, maxBytes=2 * 1024 * 1024, backupCount=3, encoding="utf-8"
        ))
    except (OSError, RuntimeError) as exc:
        # L'assenza di una directory log scrivibile non deve impedire l'avvio.
        if sys.stderr is not None:
            print(f"Impossibile inizializzare il file di log: {exc}", file=sys.stderr)

    if not handlers:
        handlers.append(logging.NullHandler())
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=handlers,
        force=True,
    )
    return log_file


def main() -> int:
    log_file = _configure_logging()
    log.info(
        "Avvio XVR Viewer | Python=%s | OS=%s | frozen=%s | OpenCV=%s | NumPy=%s | PyAV=%s",
        sys.version.split()[0], sys.platform, bool(getattr(sys, "frozen", False)),
        cv2.__version__, np.__version__, av.__version__,
    )
    if log_file:
        log.info("File log: %s", log_file)

    # I runtime hook di PyInstaller configurano i percorsi Qt e i plugin della
    # piattaforma; non impostare QT_PLUGIN_PATH o QT_QPA_PLATFORM_PLUGIN_PATH.
    app = QApplication(sys.argv)
    app.setApplicationName("XVR Viewer")
    app.setOrganizationName("XVR Viewer")

    icon = app_icon()
    app.setWindowIcon(icon)
    dlg = LoginDialog()
    dlg.setWindowIcon(icon)
    if dlg.exec() != QDialog.DialogCode.Accepted:
        return 0
    settings = dlg.settings()
    dlg.password.clear()
    win = MainWindow(settings)
    win.setWindowIcon(icon)
    win.show()
    return app.exec()


if __name__ == "__main__":
    # Inizializza il supporto multiprocessing nelle build frozen.
    from multiprocessing import freeze_support
    freeze_support()
    sys.exit(main())
