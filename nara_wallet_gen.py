#!/usr/bin/env python3
"""
╔══════════════════════════════════════════════════════╗
║       NARA Wallet Generator — 10 Wallets             ║
║       nara.build | PoMI Mining Setup                 ║
╚══════════════════════════════════════════════════════╝
Requirements: Python 3.8+, Node.js >= 18, npm
"""

import subprocess, sys, json, os, shutil, re
from datetime import datetime
from pathlib import Path

# ── Auto-install rich ──────────────────────────────────
def _ensure_rich():
    try:
        import rich
    except ImportError:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "rich", "-q"])
_ensure_rich()

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.rule import Rule
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskProgressColumn

console = Console()

# ──────────────────────────────────────────────────────
#  CONFIG
# ──────────────────────────────────────────────────────
WALLET_COUNT  = 10
OUTPUT_DIR    = Path("nara_wallets")
OUTPUT_JSON   = "nara_wallets.json"
OUTPUT_TXT    = "nara_wallets.txt"

# ──────────────────────────────────────────────────────
#  HELPERS
# ──────────────────────────────────────────────────────
def ts():
    return f"[dim]{datetime.now().strftime('%H:%M:%S')}[/dim]"

def log(msg, style="white"):
    console.print(f"{ts()} {msg}", style=style)

def run(cmd, extra_env=None):
    env = {**os.environ, **(extra_env or {})}
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True, env=env)
    return r.stdout.strip(), r.stderr.strip(), r.returncode

def banner():
    console.print(Panel(
        "[bold cyan]💳 NARA Wallet Generator[/bold cyan]\n"
        "[white]Auto-creates [bold]10 wallets[/bold] via naracli[/white]\n"
        "[dim]Each wallet stored in its own config directory[/dim]",
        border_style="bright_cyan", padding=(1, 6)
    ))

# ──────────────────────────────────────────────────────
#  STEP 1 — CHECK NODE.JS
# ──────────────────────────────────────────────────────
def check_node():
    console.print(Rule("[bold yellow]Step 1 — Check Node.js[/bold yellow]"))

    if not shutil.which("node"):
        console.print(Panel(
            "[bold red]Node.js NOT found![/bold red]\n\n"
            "Install via nvm:\n"
            "  [cyan]curl -o- https://raw.githubusercontent.com/nvm-sh/nvm/v0.39.7/install.sh | bash[/cyan]\n"
            "  [cyan]nvm install 20 && nvm use 20[/cyan]\n\n"
            "Or download: [link=https://nodejs.org]https://nodejs.org[/link]",
            title="❌ Missing Dependency", border_style="red"
        ))
        sys.exit(1)

    node_v, _, _ = run("node --version")
    npm_v,  _, _ = run("npm --version")
    log(f"✅ Node.js [bold green]{node_v}[/bold green]  |  npm [bold green]{npm_v}[/bold green]")

# ──────────────────────────────────────────────────────
#  STEP 2 — INSTALL naracli
# ──────────────────────────────────────────────────────
def install_naracli():
    console.print(Rule("[bold yellow]Step 2 — Install naracli[/bold yellow]"))

    out, _, rc = run("npx naracli --version 2>&1")
    if rc == 0 and out:
        log(f"✅ naracli [bold green]{out}[/bold green] (already installed)")
        return

    log("📦 Installing [cyan]naracli[/cyan]...", "yellow")
    _, err, rc = run("npm install -g naracli 2>&1")

    if rc != 0:
        log("[yellow]Global failed — trying local install...[/yellow]")
        run("npm install naracli 2>&1")

    out, _, rc = run("npx naracli --version 2>&1")
    if rc == 0:
        log(f"✅ naracli [bold green]{out}[/bold green] ready!", "green")
    else:
        log("[red]naracli install failed.[/red]")
        sys.exit(1)

# ──────────────────────────────────────────────────────
#  STEP 3 — CREATE 10 WALLETS
# ──────────────────────────────────────────────────────
def create_wallets(count: int) -> list[dict]:
    console.print(Rule(f"[bold yellow]Step 3 — Create {count} Wallets[/bold yellow]"))

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    wallets = []

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TaskProgressColumn(),
        console=console
    ) as progress:
        task = progress.add_task(f"[cyan]Creating wallets...", total=count)

        for i in range(1, count + 1):
            # Each wallet gets its own isolated HOME dir
            wallet_home = (OUTPUT_DIR / f"wallet_{i:02d}").resolve()
            wallet_home.mkdir(parents=True, exist_ok=True)

            progress.update(task, description=f"[cyan]Creating wallet {i:02d}/{count}...")

            # Run naracli wallet create with isolated HOME
            out, err, rc = run(
                "npx naracli wallet create --json 2>&1",
                extra_env={"HOME": str(wallet_home)}
            )

            # Try to read wallet address from the created config
            config_file = wallet_home / ".config" / "nara" / "id.json"
            address = ""
            mnemonic = ""
            private_key = ""

            if config_file.exists():
                try:
                    wdata = json.loads(config_file.read_text())
                    address     = wdata.get("address", wdata.get("publicKey", ""))
                    private_key = wdata.get("privateKey", wdata.get("secretKey", ""))
                    mnemonic    = wdata.get("mnemonic", "")
                except Exception:
                    pass

            # Fallback: extract address from CLI output
            if not address:
                addr_match = re.search(r"0x[a-fA-F0-9]{40}", out + err)
                if addr_match:
                    address = addr_match.group()

            # Fallback: extract mnemonic from CLI output (12-word phrase)
            if not mnemonic:
                mn_match = re.search(r"([a-z]+ ){11}[a-z]+", out + err)
                if mn_match:
                    mnemonic = mn_match.group().strip()

            wallet_info = {
                "index":       i,
                "address":     address     or "check config",
                "private_key": private_key or "check config",
                "mnemonic":    mnemonic    or "check config",
                "config_path": str(config_file),
                "home_dir":    str(wallet_home),
            }
            wallets.append(wallet_info)

            # Save individual wallet file
            (wallet_home / "wallet_info.json").write_text(
                json.dumps(wallet_info, indent=2)
            )

            progress.advance(task)

    return wallets

# ──────────────────────────────────────────────────────
#  SAVE RESULTS
# ──────────────────────────────────────────────────────
def save_results(wallets: list[dict]):
    # JSON
    with open(OUTPUT_JSON, "w") as f:
        json.dump(wallets, f, indent=2)

    # TXT (human-readable)
    lines = [
        "═" * 60,
        "  NARA Wallets — Generated by nara_wallet_gen.py",
        f"  Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "═" * 60, ""
    ]
    for w in wallets:
        lines += [
            f"Wallet #{w['index']:02d}",
            f"  Address     : {w['address']}",
            f"  Private Key : {w['private_key']}",
            f"  Mnemonic    : {w['mnemonic']}",
            f"  Config Path : {w['config_path']}",
            ""
        ]
    lines += [
        "═" * 60,
        "⚠  KEEP THIS FILE SECURE — NEVER SHARE PRIVATE KEYS!",
        "═" * 60
    ]
    Path(OUTPUT_TXT).write_text("\n".join(lines))

# ──────────────────────────────────────────────────────
#  PRINT WALLET TABLE
# ──────────────────────────────────────────────────────
def print_wallet_table(wallets: list[dict]):
    t = Table(
        title=f"💳 {len(wallets)} NARA Wallets Created",
        border_style="bright_cyan", style="cyan"
    )
    t.add_column("#",       style="bold white",  width=4,  no_wrap=True)
    t.add_column("Address", style="bold yellow", width=44, no_wrap=True)
    t.add_column("Config",  style="dim",         width=30, no_wrap=True)

    for w in wallets:
        addr = w["address"]
        # Shorten address for display
        if addr.startswith("0x") and len(addr) > 12:
            addr_disp = addr[:8] + "..." + addr[-6:]
        else:
            addr_disp = addr[:20] + "..." if len(addr) > 20 else addr

        config_short = ".../" + "/".join(Path(w["config_path"]).parts[-3:])
        t.add_row(str(w["index"]), addr_disp, config_short)

    console.print(t)

# ──────────────────────────────────────────────────────
#  MAIN
# ──────────────────────────────────────────────────────
def main():
    banner()

    check_node()
    install_naracli()
    wallets = create_wallets(WALLET_COUNT)
    save_results(wallets)
    print_wallet_table(wallets)

    console.print(Panel(
        f"[bold green]✅ {WALLET_COUNT} wallets created successfully![/bold green]\n\n"
        f"📁 Wallet dirs  : [cyan]{OUTPUT_DIR}/wallet_01 … wallet_{WALLET_COUNT:02d}[/cyan]\n"
        f"📄 JSON export  : [cyan]{OUTPUT_JSON}[/cyan]\n"
        f"📝 TXT export   : [cyan]{OUTPUT_TXT}[/cyan]\n\n"
        f"[bold red]⚠  KEEP PRIVATE KEYS & MNEMONICS SECURE![/bold red]\n"
        f"[dim]To mine with a specific wallet, set HOME to its directory:[/dim]\n"
        f"[cyan]HOME=./nara_wallets/wallet_01 python3 nara_miner.py[/cyan]",
        title="🎉 Done",
        border_style="bright_green",
        padding=(1, 4)
    ))

if __name__ == "__main__":
    main()
