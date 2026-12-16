-- Fades only: nothing moves.
hl.config({ animations = { enabled = true } })

hl.curve("calm", { type = "bezier", points = { { 0.3, 0.0 }, { 0.2, 1.0 } } })

hl.animation({ leaf = "global", enabled = true, speed = 2, bezier = "calm" })
hl.animation({ leaf = "windows", enabled = false })
hl.animation({ leaf = "border", enabled = true, speed = 2, bezier = "calm" })
hl.animation({ leaf = "fade", enabled = true, speed = 2, bezier = "calm" })
hl.animation({ leaf = "layers", enabled = true, speed = 2, bezier = "calm", style = "fade" })
hl.animation({ leaf = "workspaces", enabled = true, speed = 2, bezier = "calm", style = "fade" })
hl.animation({ leaf = "specialWorkspace", enabled = true, speed = 2, bezier = "calm", style = "fade" })
