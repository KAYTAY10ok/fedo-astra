-- Work set: just enough motion to follow where a window went.
hl.config({ animations = { enabled = true } })

hl.curve("snap", { type = "bezier", points = { { 0.1, 1.0 }, { 0.1, 1.0 } } })

hl.animation({ leaf = "global", enabled = true, speed = 2, bezier = "snap" })
hl.animation({ leaf = "windows", enabled = true, speed = 2, bezier = "snap", style = "popin 95%" })
hl.animation({ leaf = "border", enabled = true, speed = 2, bezier = "snap" })
hl.animation({ leaf = "fade", enabled = true, speed = 1.6, bezier = "snap" })
hl.animation({ leaf = "layers", enabled = true, speed = 1.8, bezier = "snap", style = "fade" })
hl.animation({ leaf = "workspaces", enabled = true, speed = 2, bezier = "snap", style = "slide" })
hl.animation({ leaf = "specialWorkspace", enabled = true, speed = 2, bezier = "snap", style = "slidevert" })
