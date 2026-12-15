"""Lightweight local trend analysis, event correlation and intelligence reporting."""
from bisect import bisect_left, bisect_right
from datetime import datetime, timedelta
from statistics import mean


def _average(values):
    return mean(values) if values else 0.0


def _peak(values):
    return max(values) if values else 0.0


def _percent_change(current, previous):
    if previous <= 0:
        return 0.0 if current <= 0 else None
    return ((current - previous) / previous) * 100.0


def _period_stats(rows, columns):
    result = {}
    for name, index in columns.items():
        values = [float(row[index]) for row in rows]
        result[name] = {"average": _average(values), "peak": _peak(values), "latest": values[-1] if values else 0.0}
    return result


def _index_samples(rows):
    """Pre-parse and sort sample timestamps once for binary-search window lookups."""
    parsed = []
    for row in rows:
        try:
            sample_time = datetime.strptime(row[0], "%Y-%m-%d %H:%M:%S")
            parsed.append((sample_time, row))
        except (TypeError, ValueError):
            continue
    parsed.sort(key=lambda item: item[0])
    times = [item[0] for item in parsed]
    ordered_rows = [item[1] for item in parsed]
    return times, ordered_rows


def _nearby_samples(times, rows, event_time, window_seconds=120):
    """Return samples within +/- window_seconds of event_time using bisect."""
    if not times:
        return []
    delta = timedelta(seconds=window_seconds)
    start = bisect_left(times, event_time - delta)
    end = bisect_right(times, event_time + delta)
    return rows[start:end]


class IntelligenceEngine:
    """Build summaries from locally stored SENTINEL samples and events."""
    def __init__(self, store):
        self.store = store

    def build_snapshot(self, hours=24):
        hours = max(1, int(hours))
        performance = self.store.get_performance_samples(hours=hours)
        traffic = self.store.get_traffic_samples(hours=hours)
        previous_performance = self.store.get_performance_samples(hours=hours * 2)
        previous_traffic = self.store.get_traffic_samples(hours=hours * 2)
        cutoff = (datetime.now() - timedelta(hours=hours)).strftime("%Y-%m-%d %H:%M:%S")
        previous_performance = [row for row in previous_performance if row[0] < cutoff]
        previous_traffic = [row for row in previous_traffic if row[0] < cutoff]

        current_resources = _period_stats(performance, {"cpu": 1, "memory": 2, "disk": 3})
        prior_resources = _period_stats(previous_performance, {"cpu": 1, "memory": 2, "disk": 3})
        current_traffic = _period_stats(traffic, {"download": 1, "upload": 2})
        prior_traffic = _period_stats(previous_traffic, {"download": 1, "upload": 2})

        comparisons = {}
        for metric in ("cpu", "memory", "disk"):
            comparisons[metric] = _percent_change(
                current_resources[metric]["average"], prior_resources[metric]["average"])
        for metric in ("download", "upload"):
            comparisons[metric] = _percent_change(
                current_traffic[metric]["average"], prior_traffic[metric]["average"])

        correlations = self.correlate_events(hours=hours, performance=performance, traffic=traffic)
        counts = self.store.sample_counts()
        return {
            "hours": hours,
            "performance": performance,
            "traffic": traffic,
            "resource_stats": current_resources,
            "traffic_stats": current_traffic,
            "resource_comparisons": comparisons,
            "correlations": correlations,
            "sample_counts": counts,
            "event_count": len(self.store.get_events(limit=100000)),
            "generated_at": datetime.now(),
        }

    def correlate_events(self, hours=24, performance=None, traffic=None):
        """Attach nearby resource/traffic context to recent local events.

        A nearby measurement is contextual evidence only; it does not establish cause.
        """
        if performance is None:
            performance = self.store.get_performance_samples(hours=hours)
        if traffic is None:
            traffic = self.store.get_traffic_samples(hours=hours)
        cutoff = (datetime.now() - timedelta(hours=max(1, int(hours)))).replace(microsecond=0)
        events = self.store.get_events(limit=None, since=cutoff)
        perf_times, perf_rows = _index_samples(performance)
        traffic_times, traffic_rows = _index_samples(traffic)
        output = []
        for stamp, category, severity, message in events:
            try:
                event_time = datetime.strptime(stamp, "%Y-%m-%d %H:%M:%S")
            except (TypeError, ValueError):
                continue
            if event_time < cutoff:
                continue
            nearby_perf = _nearby_samples(perf_times, perf_rows, event_time, 120)
            nearby_traffic = _nearby_samples(traffic_times, traffic_rows, event_time, 120)
            context = []
            if nearby_perf:
                context.append("nearby avg CPU {:.1f}% / RAM {:.1f}%".format(
                    _average([r[1] for r in nearby_perf]), _average([r[2] for r in nearby_perf])))
            if nearby_traffic:
                context.append("nearby avg traffic ↓ {:.1f} KB/s, ↑ {:.1f} KB/s".format(
                    _average([r[1] for r in nearby_traffic]) / 1024.0,
                    _average([r[2] for r in nearby_traffic]) / 1024.0))
            output.append({
                "timestamp": stamp, "category": category, "severity": severity,
                "message": message, "context": "; ".join(context) if context else "No nearby samples",
            })
            if len(output) >= 30:
                break
        return output


def format_intelligence_report(snapshot, hostname):
    """Return a human-readable advanced report for local observations."""
    lines = [
        "SENTINEL PRO — FINAL RELEASE INTELLIGENCE REPORT",
        "=" * 62,
        "Generated: {}".format(snapshot["generated_at"].strftime("%Y-%m-%d %H:%M:%S")),
        "Computer: {}".format(hostname),
        "Analysis window: last {} hour(s)".format(snapshot["hours"]),
        "",
        "DATA COVERAGE",
        "-" * 62,
        "Performance samples stored: {}".format(snapshot["sample_counts"]["performance"]),
        "Traffic samples stored: {}".format(snapshot["sample_counts"]["traffic"]),
        "Performance samples in window: {}".format(len(snapshot["performance"])),
        "Traffic samples in window: {}".format(len(snapshot["traffic"])),
        "Recorded events: {}".format(snapshot["event_count"]),
        "",
        "RESOURCE USAGE ANALYSIS (AVERAGE / PEAK / LATEST)",
        "-" * 62,
    ]
    for key, label in (("cpu", "CPU"), ("memory", "Memory"), ("disk", "System disk")):
        stats = snapshot["resource_stats"][key]
        change = snapshot["resource_comparisons"].get(key)
        change_text = "not available" if change is None else "{:+.1f}% vs previous window".format(change)
        lines.append("{}: {:.1f}% / {:.1f}% / {:.1f}% ({})".format(
            label, stats["average"], stats["peak"], stats["latest"], change_text))
    lines += ["", "NETWORK TRAFFIC TREND (AVERAGE / PEAK)", "-" * 62]
    for key, label in (("download", "Download"), ("upload", "Upload")):
        stats = snapshot["traffic_stats"][key]
        change = snapshot["resource_comparisons"].get(key)
        change_text = "not available" if change is None else "{:+.1f}% vs previous window".format(change)
        lines.append("{}: {:.1f} KB/s average, {:.1f} KB/s peak ({})".format(
            label, stats["average"] / 1024.0, stats["peak"] / 1024.0, change_text))
    lines += ["", "EVENT CORRELATION", "-" * 62]
    if snapshot["correlations"]:
        for item in snapshot["correlations"]:
            lines.append("{} | {} | {} | {}".format(
                item["timestamp"], item["severity"], item["category"], item["message"]))
            lines.append("  Context: {}".format(item["context"]))
    else:
        lines.append("No events were available in the selected analysis window.")
    lines += [
        "", "INTERPRETATION AND LIMITATIONS", "-" * 62,
        "Comparisons use the immediately preceding window of equal duration.",
        "No comparison is reported when prior-window samples are unavailable.",
        "Event correlation means measurements occurred near an event in time; it does not prove causation.",
        "All observations are from this computer. No remote-device scanning or telemetry upload is performed.",
        "SENTINEL is an educational monitoring tool, not antivirus software or a guaranteed intrusion detector.",
    ]
    return "\n".join(lines)
