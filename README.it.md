[🇬🇧 Read in English](README.md)

# Winget Manager v1.3.1

Interfaccia grafica desktop in Python (**CustomTkinter**) per gestire i pacchetti Windows tramite **winget** senza usare la riga di comando. Supporta la visualizzazione delle app installate, il controllo e l'esecuzione degli aggiornamenti, la gestione dei blocchi (*pin*), la ricerca/installazione online e l'esportazione delle liste, con cambio lingua istantaneo **Italiano / Inglese**.

![Winget Manager v1.3.1](assets/screenshot.png)

## Requisiti e Avvio

* **Sistema operativo:** Windows 10 / 11 con **App Installer** (`winget`) installato.
* **Python:** 3.10 o superiore.
* **Dipendenze:** `customtkinter`.

```powershell
pip install -r requirements.txt
python main.py
```

---

## Struttura dell'interfaccia

L'applicazione è organizzata in quattro aree principali dall'alto verso il basso:

### 1. Barra superiore (Catalogo online e lingua)
Serve per cercare e installare **nuovi programmi** dai repository online di Winget:
* **Campo di ricerca:** accetta il nome di un'app o un ID pacchetto (es. `VLC`, `7zip.7zip`). Premendo `Invio` avvia subito la ricerca.
* **Cerca:** esegue `winget search` e mostra i risultati nella tabella centrale.
* **Azzera:** svuota il campo di ricerca e, se la tabella mostra risultati di ricerca, la ripulisce.
* **Installa:**
  * Se sei in modalità ricerca e hai spuntato/selezionato una o più app in tabella, le installa in sequenza usando `--id <ID> --exact`.
  * Altrimenti cerca il testo inserito: se trova una corrispondenza esatta o un solo risultato lo installa; se trova più pacchetti li mostra in tabella per farti scegliere quello giusto.
* **Selettore lingua (`IT` / `EN`):** traduce istantaneamente tutti i pulsanti, le colonne e i messaggi dell'interfaccia.

### 2. Barra dei comandi principali
* **App Installate:** carica tutti i programmi rilevati sul PC (`winget list`).
* **Controlla Aggiornamenti:** elenca le app per cui è disponibile una nuova versione (`winget upgrade`).
* **Lista Pin:** mostra le app bloccate (`winget pin list`) per escluderle dagli aggiornamenti.
* **Esporta:** salva la vista corrente (rispettando eventuali filtri attivi) in formato **JSON** o **TXT**.
* **Annulla:** attivo durante l'esecuzione di un comando; interrompe immediatamente il processo `winget` attivo e tutti i suoi processi figli.
* **Includi versioni sconosciute:**
  * In *App Installate*, mostra o nasconde istantaneamente i pacchetti con versione sconosciuta (es. `Unknown`, `Sconosciuto`).
  * In *Controlla Aggiornamenti*, ricarica la lista passando il flag `--include-unknown` a `winget`.
* **Contatore di stato (a destra):** mostra lo stato corrente o il conteggio delle app visibili, totali e spuntate.

### 3. Filtro locale e Tabella centrale
* **Barra di filtro:** filtra in tempo reale le righe già caricate per Nome, ID, Versione o Disponibile/Origine. Il pulsante **Pulisci** rimuove il filtro.
* **Selezione multipla (`☐` / `☑`):** clicca sulla casella a sinistra di una riga per spuntarla, oppure clicca sull'intestazione `☐` in alto per selezionare/deselezionare tutte le righe visibili.
* **Legenda visiva delle righe:**
  * **Verde:** aggiornamento disponibile.
  * **Arancione grassetto:** app bloccata con **Pin** (caricati automaticamente in background all'avvio).
  * **Grassetto:** app con versione sconosciuta.

### 4. Barra azioni rapide e Log
Le azioni operano sulle app **spuntate e visibili** (oppure sulla singola riga evidenziata se non ci sono spunte):
* **Seleziona Tutto:** spunta o despunta tutte le righe attualmente visibili.
* **Aggiorna Selezionate:** avvia l'aggiornamento in sequenza delle app selezionate (previa conferma).
* **Pin Selezionata / Sblocca (Unpin):** aggiunge o rimuove il blocco aggiornamenti (`winget pin add` / `remove`) sull'app selezionata.
* **Rimuovi Selezionata:** disinstalla in sequenza le app selezionate (previa conferma).
* **Area Log (in basso):** mostra il comando eseguito, l'avanzamento e l'output completo di `winget`.

---

## Sicurezza e Affidabilità

L'architettura interna della v1.3.1 include diverse misure di protezione e stabilità:

| Funzionalità | Comportamento |
| :--- | :--- |
| **Risoluzione eseguibili** | `winget.exe` e `taskkill.exe` vengono risolti in percorsi assoluti escludendo la cartella corrente e quella dello script, prevenendo il *CWD hijacking*. |
| **Validazione input** | Gli argomenti passati a `winget` sono validati (nessuna `shell=True`, blocco di flag iniettati con prefisso `-` e caratteri di controllo). |
| **Installazione esatta** | Ogni installazione, aggiornamento, rimozione o pin usa `--id <ID> --exact` per evitare ambiguità o match errati. |
| **Conferme e filtri** | Aggiornamenti e disinstallazioni richiedono conferma esplicita e agiscono solo sulle righe visibili (avvisando se ci sono app spuntate ma nascoste dal filtro). |
| **Timeout e thread** | Tutti i comandi girano in thread separati con timeout automatici (`30s` refresh pin, `300s` comandi singoli, `900s` per elemento in batch) per evitare blocchi dell'interfaccia. |

---

## Licenza e Supporto

Rilasciato sotto [Licenza MIT](LICENSE).

Progetto personale condiviso così com'è (*as-is*); issue e pull request sono benvenute ma senza garanzie di manutenzione.