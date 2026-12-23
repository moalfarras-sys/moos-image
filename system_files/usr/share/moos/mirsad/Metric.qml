import QtQuick
import QtQuick.Layouts
import org.moos.ui as MoUI

MoUI.Surface {
    id: tile
    readonly property real fontScale: Qt.application.font.pointSize > 0 ? Qt.application.font.pointSize / 10 : 1
    function fs(px) { return Math.round(px * fontScale) }
    required property string title
    required property string symbol
    required property string reading
    required property color tint
    required property var samples
    required property bool percent
    property bool compact: width < 188
    Accessible.role: Accessible.StaticText
    Accessible.name: title + " " + reading
    implicitHeight: fs(compact ? 96 : 128)

    RowLayout {
        anchors { top: parent.top; left: parent.left; right: parent.right; margins: 12 }
        spacing: 7
        MoUI.SymbolIcon {
            symbol: MoUI.SymbolCatalog.resolve(tile.symbol)
            foreground: tile.tint
            implicitWidth: tile.fs(18)
            implicitHeight: tile.fs(18)
        }
        Text {
            text: tile.title
            color: tile.inkColor
            font.pixelSize: tile.fs(MoUI.Tokens.typeSecondary)
            font.weight: Font.DemiBold
            Layout.fillWidth: true
            elide: Text.ElideRight
        }
    }
    Text {
        anchors { top: parent.top; topMargin: tile.fs(36); left: parent.left; right: parent.right; margins: 12 }
        color: tile.inkColor
        text: tile.reading
        font.pixelSize: tile.fs(tile.compact ? 19 : 25)
        font.weight: Font.DemiBold
        fontSizeMode: Text.HorizontalFit
        minimumPixelSize: 13
        horizontalAlignment: Text.AlignLeft
    }
    Canvas {
        id: plot
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom; margins: 10 }
        height: tile.fs(tile.compact ? 21 : 47)
        property var history: tile.samples
        onHistoryChanged: requestPaint()
        onWidthChanged: requestPaint()
        onHeightChanged: requestPaint()
        property color lineColor: tile.tint
        onLineColorChanged: requestPaint()
        onPaint: {
            const ctx = getContext("2d")
            ctx.clearRect(0, 0, width, height)
            if (!history || history.length === 0) return
            const peak = tile.percent ? 100 : Math.max(1024, ...history)
            const x = i => history.length === 1 ? width - 3 : 3 + (width - 6) * i / (history.length - 1)
            const y = v => height - 4 - (height - 8) * Math.min(v / peak, 1)
            const last = history.length - 1
            ctx.fillStyle = Qt.alpha(lineColor, 0.11)
            for (let j = 1; j <= 3; j++) ctx.fillRect(3, Math.round(height*j/4), width-6, 1)
            ctx.beginPath()
            ctx.moveTo(x(0), y(history[0]))
            for (let i=1; i<=last; ++i) ctx.lineTo(x(i), y(history[i]))
            ctx.lineWidth = 2
            ctx.lineJoin = "round"
            ctx.strokeStyle = lineColor
            ctx.stroke()
            ctx.lineTo(x(last), height)
            ctx.lineTo(x(0), height)
            ctx.closePath()
            const wash = ctx.createLinearGradient(0, 0, 0, height)
            wash.addColorStop(0, Qt.alpha(lineColor, 0.35))
            wash.addColorStop(1, Qt.alpha(lineColor, 0.035))
            ctx.fillStyle = wash
            ctx.fill()
            ctx.beginPath()
            ctx.arc(x(last), y(history[last]), 3, 0, Math.PI * 2)
            ctx.fillStyle = lineColor
            ctx.fill()
        }
    }
}
