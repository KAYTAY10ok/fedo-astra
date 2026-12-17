pragma Singleton
import QtQuick
import Quickshell
import Quickshell.Services.Pipewire

Singleton {
    id: root

    readonly property bool available: Pipewire.ready && sink !== null
    readonly property PwNode sink: Pipewire.defaultAudioSink
    readonly property PwNode source: Pipewire.defaultAudioSource
    readonly property var sinks: Pipewire.nodes.values.filter(n => n.audio && n.isSink && !n.isStream)
    readonly property var sources: Pipewire.nodes.values.filter(n => n.audio && !n.isSink && !n.isStream)
    readonly property var streams: Pipewire.nodes.values.filter(n => n.audio && n.isSink && n.isStream)

    readonly property real volume: sink && sink.ready && sink.audio ? sink.audio.volume : 0
    readonly property bool muted: sink && sink.ready && sink.audio ? sink.audio.muted : false
    readonly property real sourceVolume: source && source.ready && source.audio ? source.audio.volume : 0
    readonly property bool sourceMuted: source && source.ready && source.audio ? source.audio.muted : false
    readonly property real limit: Prefs.get("maxVolume")

    // True while something is actually being played on the default output.
    readonly property bool playing: tracker.linkGroups.some(g => g.state === PwLinkState.Active)

    readonly property string icon: muted || volume <= 0 ? "volume-off" : volume < 0.4 ? "volume-low" : "volume"

    function label(node: var): string {
        return node ? node.description || node.nickname || node.name : "Aucun périphérique";
    }

    function streamLabel(node: var): string {
        const p = node.properties || {};
        return p["application.name"] || node.description || node.name;
    }

    function setVolume(node: var, value: real): void {
        if (node && node.ready && node.audio) {
            node.audio.muted = false;
            node.audio.volume = Math.max(0, Math.min(limit, value));
        }
    }

    function step(delta: real): void {
        setVolume(sink, Math.round((volume + delta) * 100) / 100);
    }

    function toggleMute(node: var): void {
        if (node && node.ready && node.audio)
            node.audio.muted = !node.audio.muted;
    }

    function setDefaultSink(node: var): void {
        Pipewire.preferredDefaultAudioSink = node;
    }

    function setDefaultSource(node: var): void {
        Pipewire.preferredDefaultAudioSource = node;
    }

    // Link groups report their state only once they are bound.
    PwObjectTracker {
        objects: [...root.sinks, ...root.sources, ...root.streams, ...tracker.linkGroups]
    }

    PwNodeLinkTracker {
        id: tracker

        node: root.sink
    }
}
