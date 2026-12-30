<a id="readme-top"></a>

<div align="center">

# Startup Pitch Deck

**Describe a product idea, watch AI agents argue over it, and get a pitch deck you can present in the browser**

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
      </ul>
    </li>
    <li><a href="#usage">Usage</a></li>
    <li><a href="#how-it-works">How it works</a></li>
    <li><a href="#models-and-services">Models and services</a></li>
    <li><a href="#project-structure">Project structure</a></li>
    <li><a href="#limits">Limits</a></li>
    <li><a href="#troubleshooting">Troubleshooting</a></li>
    <li><a href="#acknowledgments">Acknowledgments</a></li>
  </ol>
</details>

---

## About the project

<img src="docs/images/start.png" alt="The start page: a box for the idea on the left, and the six steps it goes through on the right" width="100%">

Most deck generators go straight from a prompt to slides. This one questions the idea first. One
analyst makes the case for it and another makes the case against. A strategist reworks the idea, a
critic marks up each version, and only then are the slides written.

> **The core idea.** A pitch is better when it has already faced the hard questions. The critic's
> notes stay on the page next to each proposal, so you can prepare answers as well as slides.

### Highlights

| Highlight | What it means |
|---|---|
| **Argued from both sides** | Separate agents write the case for and the case against, then a third weighs them |
| **Marked up by a critic** | Each proposal is criticised; the second version has to answer the first round's critique |
| **Looks things up** | The analysts, the strategist and the critic can search the web while they work |
| **Progress you can read** | Each argument appears in the web page as soon as it is written |
| **A deck in one HTML file** | Present it with the arrow keys, open it full screen, or download it |

<p align="right">(<a href="#readme-top">back to top</a>)</p>

---

## Getting started

### Prerequisites

| Requirement | Notes |
|---|---|
| **[uv](https://docs.astral.sh/uv/getting-started/installation/)** | Installs Python 3.13 and the packages |
| **Python 3.12 or 3.13** | The pinned packages failed to install on 3.14 |
| **A [Groq API key](https://console.groq.com/keys)** | Runs the models |
| **A [Pexels API key](https://www.pexels.com/api/)** | Optional. Without it, slides are made without photos |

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
   PEXELS_API_KEY=your-key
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
| Photos | `PEXELS_API_KEY` in `.env` | none, optional |
| Critique rounds | `ROUNDS` in `server.py`, `max_iterations` in `main.py` | 2 |
| People waiting | `MAX_WAITING` in `server.py` | 5 |
| Longest run | `RUN_TIMEOUT` in `server.py` | 40 minutes |
| Photos per deck | `MAX_IMAGES` in `agents/pitch_deck/pitch_deck.py` | 4 |
| Models | `model_name` in each file under `agents/` | see [Models and services](#models-and-services) |

### Let other people use it

To open it to your local network, run this and share `http://<your-ip>:8000`:

```sh
uvicorn server:app --host 0.0.0.0
```

There is no login. Anyone who can open the page can spend your Groq quota, so add a login and https
in front of it before putting it on the internet. Keep it to one server process: runs are held in
memory and are not shared between workers.

<p align="right">(<a href="#readme-top">back to top</a>)</p>

---

## Usage

1. Describe the idea in 30 to 2,000 characters: what it is, who pays, where it is used, what it costs.
2. Press **Make the deck**. Runs happen one at a time, so you may wait for someone else's to finish.
3. Read the arguments as they arrive. You can close the page and come back to the same address.
4. When the deck is ready, open it full size or download it.

| Key in the deck | Action |
|---|---|
| `→`, `Space`, `Page Down` | Next slide |
| `←`, `Page Up` | Previous slide |
| `Home`, `End` | First or last slide |
| `F` | Full screen |

Decks are also saved as `output/pitch_deck_1.html`, `output/pitch_deck_2.html` and so on.

> **Check every number before you show a deck to anyone.** The agents can get facts wrong or make up
> figures, and the slides do not list their sources.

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
    C -- "round 2: done" --> L["Slide plan"]
    L --> D["Slides, one<br/>at a time"]
    D --> H["Deck, one<br/>HTML file"]
    W(["Web search"]) -.-> O & P & N & C
    X(["Pexels photos"]) -.-> D
```

1. The two analysts, the strategist and the critic each decide when to search the web.
2. The verdict condenses both analyses to about 200 words. The strategist and the slides work from it.
3. The strategist and the critic go back and forth for a fixed number of rounds.
4. The deck model plans 8 to 10 slides, then writes each one as HTML. If a slide comes back empty, its
   planned bullet points are used instead.
5. [LangGraph](https://langchain-ai.github.io/langgraph/) runs the steps and passes one shared state
   between them. `server.py` listens to its updates, and the page asks for them every two seconds.

The slides are HTML written by a model, so the web app shows them in a sandbox, cut off from the rest
of the site. A malformed tool call is tried up to four times before the run fails.

<p align="right">(<a href="#readme-top">back to top</a>)</p>

---

## Models and services

| Service | Where |
|---|---|
| **Groq** `openai/gpt-oss-20b` | Both analysts, the verdict, the strategist and the critic |
| **Groq** `openai/gpt-oss-120b` | The slide plan and the slides |
| **[ddgs](https://pypi.org/project/ddgs/)** | Web search, no key needed |
| **Pexels** | Slide photos |
| **Public CDNs** | Tailwind CSS, fonts, icons and charts inside the deck |

<p align="right">(<a href="#readme-top">back to top</a>)</p>

---

## Project structure

| Path | Contents |
|---|---|
| `server.py` | Web app: starts runs, reports progress, serves decks |
| `static/index.html` | The web page |
| `main.py` | Runs the pipeline from the command line |
| `graphs/market_research_graph.py` | The order of the steps and the critique loop |
| `states/agent_state.py` | The state shared by every step |
| `agents/market_analyst/` | The case for, the case against and the verdict |
| `agents/innovation/` | The strategist and the critic |
| `agents/pitch_deck/pitch_deck.py` | Plans and writes the slides |
| `tools/` | Web search, photo search and saving the deck |
| `templates/pitch_deck_template.html` | The deck's frame: navigation, fonts, full screen |

`tools/save_pitch_deck_ppt.py` can turn slide data into a PowerPoint file, but nothing calls it yet.

<p align="right">(<a href="#readme-top">back to top</a>)</p>

---

## Limits

- **Groq quota.** An account limited to 8,000 tokens a minute, 200,000 tokens a day and 100 requests a
  day per model takes several minutes per deck and can make only a few decks a day. Your limits are at
  [console.groq.com](https://console.groq.com/settings/limits).
- **Needs a connection to present.** The deck loads its styles, fonts and photos from the internet.
- **Restarting the server forgets its runs.** Finished decks stay in `output/`.
- **No speaker notes yet.** The deck has a Notes button, but the slides are written without notes.
- **Printing gives one slide.** Only the slide on screen is printed.

<p align="right">(<a href="#readme-top">back to top</a>)</p>

---

## Troubleshooting

| Problem | Solution |
|---|---|
| Packages fail to build during install | Check `python --version`; use 3.12 or 3.13 |
| "The server has no GROQ_API_KEY" | Add it to `.env` in the project folder, then restart the server |
| "The Groq usage limit has been reached" | Wait for the quota to free up, or use an account with higher limits |
| "That run is gone" | The server was restarted. Start the idea again, or look in `output/` |
| "The run stopped because of an error" | The full error is in the terminal running the server |
| Slides have no photos | Set `PEXELS_API_KEY`; there is also a limit of 4 photos per deck |
| Port 8000 is already in use | `uvicorn server:app --port 8100` |

<p align="right">(<a href="#readme-top">back to top</a>)</p>

---

## Acknowledgments

- [LangGraph](https://langchain-ai.github.io/langgraph/), [Groq](https://groq.com) and [Pexels](https://www.pexels.com)
- [Best-README-Template](https://github.com/othneildrew/Best-README-Template), the structure of this page

<p align="right">(<a href="#readme-top">back to top</a>)</p>
