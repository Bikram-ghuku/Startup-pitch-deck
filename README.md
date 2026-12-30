<a id="readme-top"></a>

<div align="center">

# Startup Pitch Deck

**Describe a product idea, let AI agents argue over it, then finish and present the deck they write**

[Quick start](#getting-started) &middot; [How it works](#how-it-works) &middot; [Limits](#limits) &middot; [Troubleshooting](#troubleshooting)

</div>

<details>
  <summary><strong>Table of contents</strong></summary>
  <ol>
    <li><a href="#about-the-project">About the project</a></li>
    <li>
      <a href="#getting-started">Getting started</a>
      <ul>
        <li><a href="#prerequisites">Prerequisites</a></li>
        <li><a href="#installation">Installation</a></li>
        <li><a href="#configuration">Configuration</a></li>
        <li><a href="#let-other-people-use-it">Let other people use it</a></li>
        <li><a href="#deploy-on-a-server">Deploy on a server</a></li>
      </ul>
    </li>
    <li><a href="#usage">Usage</a></li>
    <li><a href="#how-it-works">How it works</a></li>
    <li><a href="#models-and-services">Models and services</a></li>
    <li><a href="#project-structure">Project structure</a></li>
    <li><a href="#testing">Testing</a></li>
    <li><a href="#limits">Limits</a></li>
    <li><a href="#troubleshooting">Troubleshooting</a></li>
    <li><a href="#acknowledgments">Acknowledgments</a></li>
  </ol>
</details>

---

## About the project

<img src="docs/images/workspace.png" alt="The editor: slide thumbnails on the left, the money slide in the middle, and a list of what is left to finish on the right" width="100%">

Most deck generators go straight from a prompt to slides. This one questions the idea first. One
analyst makes the case for it and another makes the case against. A strategist reworks the idea, a
critic marks up each version, and only then is the deck written. You finish it in the browser.

> **The core idea.** The agents never fill in what only you know. Your results, team and funding are
> left as dashed boxes, market facts must quote a search result, and guesses about money are labelled
> until you replace them.

### Highlights

| Highlight | What it means |
|---|---|
| **Argued from both sides** | Separate agents write the case for and the case against, then a third weighs them |
| **Marked up by a critic** | Each proposal is criticised; the second version has to answer the first round's critique |
| **Looks things up** | The analysts, the strategist and the critic can search the web while they work |
| **A list of what is left** | The editor shows each blank and guess still open, and takes you to it |
| **Edit on the slide** | Click any words or figure and type. New figures redraw the payback chart, and every change can be undone |
| **Your own photos** | Add photos to five of the slides; the layout makes room for them |
| **Ready to present** | Ten slides with speaker notes, in the browser, as a PDF or as one HTML file |

<p align="right">(<a href="#readme-top">back to top</a>)</p>

---

## Getting started

### Prerequisites

| Requirement | Notes |
|---|---|
| **[uv](https://docs.astral.sh/uv/getting-started/installation/)** | Installs Python 3.13 and the packages |
| **Python 3.12 or 3.13** | The pinned packages failed to install on 3.14 |
| **A [Groq API key](https://console.groq.com/keys)** | Runs the models |

### Installation

1. Clone the repository.
   ```sh
   git clone https://github.com/Bikram-ghuku/Startup-pitch-deck.git
   cd Startup-pitch-deck
   ```
2. Install the packages.
   ```sh
   uv venv -p 3.13 .venv
   source .venv/bin/activate      # Windows: .venv\Scripts\activate
   uv pip install -r requirements.txt
   ```
3. Create a file called `.env` in the project folder. Git ignores it.
   ```sh
   GROQ_API_KEY=your-key
   ```
4. Start the web app and open [http://localhost:8000](http://localhost:8000).
   ```sh
   uvicorn server:app
   ```

| Command | Effect |
|---|---|
| `uvicorn server:app` | The web app, for this computer only |
| `uvicorn server:app --port 8100` | Use another port |
| `python main.py` | No web page: runs the idea written in `main.py` and prints each step |

### Configuration

| Area | Setting | Default |
|---|---|---|
| Groq | `GROQ_API_KEY` in `.env` | none, required |
| Critique rounds | `ROUNDS` in `server.py`, `max_iterations` in `main.py` | 2 |
| People waiting | `MAX_WAITING` in `server.py` | 5 |
| Longest run | `RUN_TIMEOUT` in `server.py` | 20 minutes |
| Search results used in the deck | `MAX_SOURCES` in `agents/pitch_deck/pitch_deck.py` | 8 |
| Models | `model_name` in each file under `agents/` | see [Models and services](#models-and-services) |

### Let other people use it

To open it to your local network, run this and share `http://<your-ip>:8000`:

```sh
uvicorn server:app --host 0.0.0.0
```

There is no login. Anyone who can open the page can spend your Groq quota, so add a login and https
in front of it before putting it on the internet. Anyone with a deck's link can also edit it. Keep it to
one server process, because runs are not shared between workers.

### Deploy on a server

With Docker, on any machine:

```sh
docker build -t slide-gen .
docker run -p 8000:8000 --env-file .env -v slide-gen:/app/output slide-gen
```

**Continuous deploy.** `.github/workflows/deploy.yml` runs on every push to `langgraph` or `web-app`:

| Job | What it does |
|---|---|
| `test` | Runs the offline tests |
| `image` | Builds the image and checks it behind nginx, with the server's own `location` file |
| `publish` | Pushes `ghcr.io/bikram-ghuku/startup-pitch-deck`, tagged with the commit (x86 only) |
| `deploy` | Starts that image on the server, and goes back to the last one if it does not become healthy |

It expects a server that already runs the nginx container from
[Setu](https://github.com/Bikram-ghuku/sarvam-hackathon#deploy-on-a-server). Set it up once, from your
own machine:

```sh
deploy/setup.sh opc@<server-ip> -i ~/.ssh/<your-key>
```

This copies your `GROQ_API_KEY` and the deploy files to `~/slide-gen` on the server, adds `/slide-gen/`
to nginx, and gives GitHub a new key that can only run `deploy/deploy.sh`. Until then the `deploy` job is
skipped. After changing `deploy/` or the Groq key, run it again. A deploy stops any deck being written
at that moment; finished decks are kept.

<p align="right">(<a href="#readme-top">back to top</a>)</p>

---

## Usage

1. Describe the idea in 30 to 2,000 characters: what it is, who pays, where it is used, what it costs.
2. While the agents work, add your results, team and how much you are raising. Runs happen one at a
   time, so you may wait for someone else's to finish.
3. Click any words or figure on a slide to change it. `Enter` saves, `Esc` cancels. On a phone, the
   words are listed below the slide instead.
4. Work through the **left to finish** list. Correct each guess about money, or press **Keep** if it is
   right.
5. Press **Add a photo** on a slide to use one of your own, and pick the deck's colours.
6. Press **Present**, or download the deck as a PDF or a web page.

<table>
<tr>
<td width="50%"><img src="docs/images/start.png" alt="The home page: a box for the idea above slides from a sample deck"></td>
<td width="50%"><img src="docs/images/running.png" alt="A deck being written: four stages, and questions about results, team and funding"></td>
</tr>
<tr>
<td align="center">Starting from one paragraph</td>
<td align="center">While the agents argue</td>
</tr>
</table>

| Key in the deck | Action |
|---|---|
| `→`, `Space`, `Page Down` | Next slide |
| `←`, `Page Up` | Previous slide |
| `Home`, `End` | First or last slide |
| `N` | Speaker notes |
| `F` | Full screen |

**Your decks** lists the decks made in this browser. They are stored on the server in
`output/runs/`, and their photos in `output/images/`. Deleting a deck leaves its photos there.
`python main.py` saves decks as `output/pitch_deck_1.html`, `output/pitch_deck_2.html` and so on.

<p align="right">(<a href="#readme-top">back to top</a>)</p>

---

## How it works

```mermaid
flowchart LR
    I["Your idea"] --> O["The case for"]
    O --> P["The case against"]
    P --> S["The verdict"]
    S --> N["Proposal"]
    N --> C["Critic"]
    C -- "round 1: rework it" --> N
    C -- "round 2: done" --> L["Words for<br/>ten slides"]
    L --> D["Check every<br/>claim"]
    D --> H["Fixed layouts<br/>draw the deck"]
    W(["Web search"]) -.-> O & P & N & C
    H <--> E["You edit"]
```

1. The two analysts, the strategist and the critic each decide when to search the web.
2. The verdict condenses both analyses to about 200 words. The strategist works from it.
3. The strategist and the critic go back and forth for a fixed number of rounds.
4. The deck model writes only words and assumptions, as JSON that must match a schema. It never writes
   HTML.
5. Code checks the result, then draws the slides from fixed layouts and works out the payback chart.
6. [LangGraph](https://langchain-ai.github.io/langgraph/) runs the steps and passes one shared state
   between them.

| What the model writes | What happens to it |
|---|---|
| Results, team or a sum to raise | Dropped unless it quotes your description word for word |
| A market fact | Dropped unless its quote and its numbers are in the search result it names |
| Any other number | Rewritten without it. If one is left, it is highlighted on the slide |
| Prices, costs and sales | Labelled as guesses until you confirm them |

A matching quote shows where a fact came from, not that the website is right. Follow the links before
you rely on them.

<p align="right">(<a href="#readme-top">back to top</a>)</p>

---

## Models and services

| Service | Where |
|---|---|
| **Groq** `openai/gpt-oss-20b` | Both analysts, the verdict, the strategist and the critic |
| **Groq** `openai/gpt-oss-120b` | The words and assumptions in the deck |
| **[ddgs](https://pypi.org/project/ddgs/)** | Web search, no key needed |
| **Google Fonts** | Type in the app and the decks |

<p align="right">(<a href="#readme-top">back to top</a>)</p>

---

## Project structure

| Path | Contents |
|---|---|
| `server.py` | Web app: starts runs, saves them, edits and serves decks |
| `static/` | The web page |
| `main.py` | Runs the pipeline from the command line |
| `graphs/market_research_graph.py` | The order of the steps and the critique loop |
| `states/agent_state.py` | The state shared by every step |
| `agents/market_analyst/` | The case for, the case against and the verdict |
| `agents/innovation/` | The strategist and the critic |
| `agents/search_loop.py` | Web search for the four agents that use it |
| `agents/pitch_deck/content.py` | What a deck contains, the checks on it, and the sums |
| `agents/pitch_deck/render.py` | The ten slide layouts and the chart |
| `agents/pitch_deck/pitch_deck.py` | Asks the model for the words |
| `tools/` | Web search and uploaded photos |
| `templates/` | The deck's styles and navigation, and the sample deck |
| `tests/test_deck.py` | Offline checks on the deck |
| `Dockerfile`, `deploy/` | The image, and the files the server uses |
| `.github/workflows/deploy.yml` | Tests, builds and deploys each push |

`tools/save_pitch_deck_ppt.py` can turn slide data into a PowerPoint file, but nothing calls it yet.

<p align="right">(<a href="#readme-top">back to top</a>)</p>

---

## Testing

```sh
python tests/test_deck.py      # no key needed
```

It checks that invented facts are dropped, the sums are right, text is escaped, only the intended
fields can be edited, and only real images are accepted.

<p align="right">(<a href="#readme-top">back to top</a>)</p>

---

## Limits

- **Groq quota.** An account limited to 8,000 tokens a minute, 200,000 tokens a day and 100 requests a
  day per model takes a few minutes per deck and can make only a few decks a day. Your limits are at
  [console.groq.com](https://console.groq.com/settings/limits).
- **Wording can still be wrong.** Numbers are checked; sentences without one are not. Read every slide.
- **No stock photos.** Decks come with icons and a chart; photos are yours to add.
- **One deck shape.** Every deck has the same ten slides, in one of five palettes.
- **Fonts need a connection.** Offline, decks use the system font.

<p align="right">(<a href="#readme-top">back to top</a>)</p>

---

## Troubleshooting

| Problem | Solution |
|---|---|
| Packages fail to build during install | Check `python --version`; use 3.12 or 3.13 |
| "The server has no GROQ_API_KEY" | Add it to `.env` in the project folder, then restart the server |
| "The Groq usage limit has been reached" | Wait for the quota to free up, or use an account with higher limits |
| "The server restarted during this run" | Press **Try again**. Finished decks are kept |
| "The run stopped because of an error" | The full error is in the terminal running the server |
| Port 8000 is already in use | `uvicorn server:app --port 8100` |

<p align="right">(<a href="#readme-top">back to top</a>)</p>

---

## Acknowledgments

- [LangGraph](https://langchain-ai.github.io/langgraph/), [Groq](https://groq.com) and [Lucide](https://lucide.dev) icons (ISC licence)
- [Best-README-Template](https://github.com/othneildrew/Best-README-Template), the structure of this page

<p align="right">(<a href="#readme-top">back to top</a>)</p>
