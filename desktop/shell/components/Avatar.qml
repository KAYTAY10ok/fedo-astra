import QtQuick
import qs.services

Cover {
    radius: width / 2
    fallback: "user"
    // The revision defeats the pixmap cache when the picture is replaced in place.
    source: Brand.hasFace ? Paths.fileUrl(Brand.facePath) + "?" + Brand.faceRevision : ""
    border.width: 1
    border.color: Theme.lineStrong
}
