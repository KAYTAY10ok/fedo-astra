import QtQuick
import qs.services

// Text styles of the design system.
Text {
    id: root

    // display, title, heading, body, dim, caption, mono, label
    property string kind: "body"
    property int size: ({ display: 44, title: 22, heading: 15, body: 13, dim: 13, caption: 11, mono: 12, label: 10 })[kind]

    color: kind === "dim" || kind === "caption" ? Theme.fgDim : kind === "label" ? Theme.muted : Theme.fg
    elide: Text.ElideRight
    textFormat: Text.PlainText
    verticalAlignment: Text.AlignVCenter
    renderType: Text.NativeRendering

    font {
        family: kind === "mono" ? Theme.fontMono : Theme.fontUi
        pixelSize: size
        weight: kind === "title" || kind === "heading" ? Font.DemiBold : kind === "label" ? Font.DemiBold : kind === "display" ? Font.Light : Font.Normal
        letterSpacing: kind === "label" ? 1.1 : kind === "title" ? -0.3 : 0
        capitalization: kind === "label" ? Font.AllUppercase : Font.MixedCase
        features: ({ "tnum": 1 })
    }
}
