#!/usr/bin/env python3
"""
LLM Infrastructure Test Runner
LLM Observability Stack v2.0

Main entry point for running infrastructure tests with custom reporting.
"""

import os
import sys
import json
import argparse
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Optional

import click
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from jinja2 import Template

console = Console()

# Directory paths
SCRIPT_DIR = Path(__file__).parent
TESTS_DIR = SCRIPT_DIR / "tests"
REPORTS_DIR = SCRIPT_DIR / "reports"


def ensure_reports_dir():
    """Ensure reports directory exists."""
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)


def run_pytest(
    markers: Optional[str] = None,
    verbose: bool = True,
    html_report: bool = True,
    json_report: bool = True,
    extra_args: Optional[list] = None
) -> int:
    """Run pytest with specified options."""

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    cmd = ["python", "-m", "pytest", str(TESTS_DIR)]

    # Add marker filter
    if markers:
        cmd.extend(["-m", markers])

    # Verbosity
    if verbose:
        cmd.append("-v")

    # HTML report
    if html_report:
        html_path = REPORTS_DIR / f"infratest_{timestamp}.html"
        cmd.extend(["--html", str(html_path), "--self-contained-html"])

    # JSON report
    if json_report:
        json_path = REPORTS_DIR / f"results_{timestamp}.json"
        cmd.extend(["--json-report", "--json-report-file", str(json_path)])

    # Additional arguments
    if extra_args:
        cmd.extend(extra_args)

    console.print(f"\n[bold blue]Running: [/bold blue]{' '.join(cmd)}\n")

    result = subprocess.run(cmd, cwd=str(SCRIPT_DIR))

    return result.returncode


def print_summary(json_path: Path):
    """Print test results summary from JSON report."""
    if not json_path.exists():
        console.print("[yellow]No JSON report found[/yellow]")
        return

    with open(json_path) as f:
        data = json.load(f)

    summary = data.get("summary", {})

    # Create summary table
    table = Table(title="Test Results Summary", show_header=True, header_style="bold cyan")
    table.add_column("Metric", style="bold")
    table.add_column("Value", justify="right")

    table.add_row("Total Tests", str(summary.get("total", 0)))
    table.add_row("Passed", f"[green]{summary.get('passed', 0)}[/green]")
    table.add_row("Failed", f"[red]{summary.get('failed', 0)}[/red]")
    table.add_row("Skipped", f"[yellow]{summary.get('skipped', 0)}[/yellow]")
    table.add_row("Errors", f"[red]{summary.get('error', 0)}[/red]")

    # Calculate pass rate
    total = summary.get("total", 0)
    passed = summary.get("passed", 0)
    pass_rate = (passed / total * 100) if total > 0 else 0
    table.add_row("Pass Rate", f"{pass_rate:.1f}%")

    # Duration
    duration = data.get("duration", 0)
    table.add_row("Duration", f"{duration:.1f}s")

    console.print(table)

    # Print failed tests if any
    failed_tests = [
        t for t in data.get("tests", [])
        if t.get("outcome") == "failed"
    ]

    if failed_tests:
        console.print("\n[bold red]Failed Tests:[/bold red]")
        for test in failed_tests:
            console.print(f"  [red]✗[/red] {test.get('nodeid')}")
            if test.get("call", {}).get("longrepr"):
                # Print first line of error
                error = test["call"]["longrepr"].split("\n")[0]
                console.print(f"    [dim]{error}[/dim]")


@click.group()
def cli():
    """LLM Infrastructure Test Runner"""
    pass


@cli.command()
@click.option("--markers", "-m", default=None, help="Pytest markers to filter tests (e.g., 'gpu', 'critical')")
@click.option("--verbose", "-v", is_flag=True, default=True, help="Verbose output")
@click.option("--no-html", is_flag=True, help="Disable HTML report")
@click.option("--no-json", is_flag=True, help="Disable JSON report")
@click.option("--quick", "-q", is_flag=True, help="Run only smoke and critical tests")
@click.option("--gpu-only", is_flag=True, help="Run only GPU tests")
@click.option("--k8s-only", is_flag=True, help="Run only Kubernetes tests")
@click.option("--llm-only", is_flag=True, help="Run only LLM endpoint tests")
@click.option("--perf-only", is_flag=True, help="Run only performance tests")
def run(markers, verbose, no_html, no_json, quick, gpu_only, k8s_only, llm_only, perf_only):
    """Run infrastructure tests."""

    ensure_reports_dir()

    console.print(Panel.fit(
        "[bold cyan]LLM Infrastructure Test Suite[/bold cyan]\n"
        "LLM Observability Stack v2.0",
        border_style="cyan"
    ))

    # Determine markers
    if quick:
        markers = "smoke or critical"
    elif gpu_only:
        markers = "gpu"
    elif k8s_only:
        markers = "k8s"
    elif llm_only:
        markers = "llm"
    elif perf_only:
        markers = "performance"

    if markers:
        console.print(f"[dim]Running tests with markers: {markers}[/dim]")

    # Run tests
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console
    ) as progress:
        task = progress.add_task("Running tests...", total=None)

        exit_code = run_pytest(
            markers=markers,
            verbose=verbose,
            html_report=not no_html,
            json_report=not no_json
        )

        progress.update(task, completed=True)

    # Print summary
    if not no_json:
        # Find the most recent JSON report
        json_files = sorted(REPORTS_DIR.glob("results_*.json"), reverse=True)
        if json_files:
            print_summary(json_files[0])

    # Print report locations
    console.print(f"\n[dim]Reports saved to: {REPORTS_DIR}[/dim]")

    sys.exit(exit_code)


@cli.command()
def smoke():
    """Run quick smoke tests."""
    ensure_reports_dir()
    console.print("[bold]Running smoke tests...[/bold]")
    exit_code = run_pytest(markers="smoke")
    sys.exit(exit_code)


@cli.command()
def critical():
    """Run critical tests only."""
    ensure_reports_dir()
    console.print("[bold]Running critical tests...[/bold]")
    exit_code = run_pytest(markers="critical")
    sys.exit(exit_code)


@cli.command()
def all():
    """Run all tests."""
    ensure_reports_dir()
    console.print("[bold]Running all tests...[/bold]")
    exit_code = run_pytest()
    sys.exit(exit_code)


@cli.command()
@click.argument("report_type", type=click.Choice(["html", "json", "all"]), default="all")
def list_reports(report_type):
    """List available test reports."""
    ensure_reports_dir()

    table = Table(title="Available Reports", show_header=True)
    table.add_column("Filename", style="cyan")
    table.add_column("Size", justify="right")
    table.add_column("Created", justify="right")

    patterns = []
    if report_type in ["html", "all"]:
        patterns.append("*.html")
    if report_type in ["json", "all"]:
        patterns.append("*.json")

    for pattern in patterns:
        for f in sorted(REPORTS_DIR.glob(pattern), reverse=True):
            stat = f.stat()
            size = f"{stat.st_size / 1024:.1f} KB"
            created = datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M")
            table.add_row(f.name, size, created)

    console.print(table)


@cli.command()
@click.option("--days", "-d", default=7, help="Delete reports older than N days")
def clean(days):
    """Clean old test reports."""
    ensure_reports_dir()

    import time
    cutoff = time.time() - (days * 86400)
    deleted = 0

    for f in REPORTS_DIR.glob("*"):
        if f.is_file() and f.stat().st_mtime < cutoff:
            f.unlink()
            deleted += 1
            console.print(f"[dim]Deleted: {f.name}[/dim]")

    console.print(f"[green]Cleaned {deleted} old reports[/green]")


if __name__ == "__main__":
    cli()
