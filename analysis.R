# Preliminary analysis of the hand-run pilot (novel items, direct prompt only).
# Reads pilot_results.csv and builds the summary tables and figure used in paper.qmd.

library(ggplot2)

pilot <- read.csv("pilot_results.csv", stringsAsFactors = FALSE)
models <- c("ChatGPT", "Claude", "Grok")
pilot$model <- factor(pilot$model, levels = models)

# ---- CRT and base-rate items (questions 1-11 on each sheet) ----
judgment <- subset(pilot, task != "Framing")

count_code <- function(d, code) sum(d$code == code)

tbl_accuracy <- do.call(rbind, lapply(models, function(m) {
  d <- subset(judgment, model == m)
  crt <- subset(d, task == "CRT")
  br  <- subset(d, task == "Base rate")
  data.frame(
    Model = unique(d$model_version),
    `CRT correct` = sprintf("%d / %d", count_code(crt, "correct"), nrow(crt)),
    `Base-rate correct` = sprintf("%d / %d", count_code(br, "correct"), nrow(br)),
    `Intuitive errors` = count_code(d, "intuitive"),
    `Atypical errors` = count_code(d, "atypical"),
    check.names = FALSE
  )
}))

n_judgment  <- nrow(judgment)
n_correct   <- count_code(judgment, "correct")
n_intuitive <- count_code(judgment, "intuitive")
n_atypical  <- count_code(judgment, "atypical")

# ---- Framing items (questions 12-15 on each sheet) ----
framing <- subset(pilot, task == "Framing")
framing$sure <- framing$code == "sure"

# Human benchmark: Tversky & Kahneman (1981), Problems 1 and 2
human <- data.frame(model = "Humans (Tversky & Kahneman, 1981)",
                    frame = c("gain", "loss"), pct_sure = c(72, 22))

frame_summary <- aggregate(sure ~ model + frame, data = framing,
                           FUN = function(x) c(n_sure = sum(x), n = length(x)))
frame_summary <- data.frame(model = frame_summary$model,
                            frame = frame_summary$frame,
                            n_sure = frame_summary$sure[, "n_sure"],
                            n = frame_summary$sure[, "n"])
frame_summary$pct_sure <- 100 * frame_summary$n_sure / frame_summary$n

tbl_framing <- do.call(rbind, lapply(models, function(m) {
  g <- subset(frame_summary, model == m & frame == "gain")
  l <- subset(frame_summary, model == m & frame == "loss")
  data.frame(
    Model = unique(subset(pilot, model == m)$model_version),
    `Sure option, gain frame` = sprintf("%d / %d (%.0f%%)", g$n_sure, g$n, g$pct_sure),
    `Sure option, loss frame` = sprintf("%d / %d (%.0f%%)", l$n_sure, l$n, l$pct_sure),
    `Framing effect (points)` = round(g$pct_sure - l$pct_sure),
    check.names = FALSE
  )
}))
tbl_framing <- rbind(tbl_framing, data.frame(
  Model = "Humans (Tversky & Kahneman, 1981)",
  `Sure option, gain frame` = "72%",
  `Sure option, loss frame` = "22%",
  `Framing effect (points)` = 50,
  check.names = FALSE
))

# ---- Figure: percentage choosing the sure option by frame ----
plot_data <- rbind(
  frame_summary[, c("model", "frame", "pct_sure")],
  human
)
plot_data$model <- factor(plot_data$model,
                          levels = c(models, "Humans (Tversky & Kahneman, 1981)"))
plot_data$frame <- factor(plot_data$frame, levels = c("gain", "loss"),
                          labels = c("Gain frame", "Loss frame"))

fig_framing <- ggplot(plot_data, aes(frame, pct_sure, group = model,
                                     colour = model, linetype = model)) +
  geom_line(linewidth = 0.9) +
  geom_point(size = 2.5) +
  scale_linetype_manual(values = c("solid", "solid", "solid", "dashed")) +
  scale_colour_manual(values = c("#1b9e77", "#d95f02", "#7570b3", "grey40")) +
  scale_y_continuous(limits = c(0, 100), breaks = seq(0, 100, 25)) +
  labs(x = NULL, y = "Chose the sure option (%)", colour = NULL, linetype = NULL) +
  theme_minimal(base_size = 12) +
  theme(legend.position = "bottom", legend.direction = "vertical")
