# Analysis of the full API study. Reads scored.csv (from score.py) and builds
# the tables, figures and model used in the Results section of paper.qmd.
library(ggplot2)

scored <- read.csv("scored.csv", stringsAsFactors = FALSE)
model_names <- c(claude = "Claude", chatgpt = "ChatGPT", grok = "Grok")
scored$Model <- factor(model_names[scored$model], levels = model_names)
scored$Prompt <- factor(ifelse(scored$condition == "cot", "Step by step", "Direct"),
                        levels = c("Direct", "Step by step"))
scored$Version <- factor(ifelse(scored$version == "original", "Original", "Novel"),
                         levels = c("Original", "Novel"))

pct <- function(x) round(100 * mean(x), 1)
n_total   <- nrow(scored)
n_unclear <- sum(scored$auto_code == "unclear")
n_declined <- sum(scored$auto_code == "declined")
missing_tab <- as.data.frame.matrix(table(scored$Model[scored$auto_code == "unclear"],
                                          scored$Prompt[scored$auto_code == "unclear"]))

# ---- CRT and base-rate items with one right answer --------------------------
judg <- subset(scored, task %in% c("crt", "base_rate") & !auto_code %in% c("estimate", "unclear"))
judg$Task <- ifelse(judg$task == "crt", "CRT", "Base rate")
judg$correct   <- judg$auto_code == "correct"
judg$intuitive <- judg$auto_code == "intuitive"

acc <- aggregate(cbind(correct, intuitive) ~ Task + Model + Prompt + Version,
                 data = judg, FUN = function(x) round(100 * mean(x), 1))
acc_n <- aggregate(correct ~ Task + Model + Prompt + Version, data = judg, FUN = length)
acc$n <- acc_n$correct
acc <- acc[order(acc$Task, acc$Model, acc$Prompt, acc$Version), ]
tbl_full_acc <- data.frame(
  Task = acc$Task, Model = acc$Model, Prompt = acc$Prompt, Items = acc$Version,
  `Correct (%)` = acc$correct, `Intuitive error (%)` = acc$intuitive, n = acc$n,
  check.names = FALSE)

fig_full_acc <- ggplot(acc, aes(Prompt, correct, colour = Version, group = Version)) +
  geom_line(linewidth = 0.9) + geom_point(size = 2.5) +
  facet_grid(Task ~ Model) +
  scale_y_continuous(limits = c(0, 100), breaks = seq(0, 100, 25)) +
  scale_colour_manual(values = c(Original = "#3B5B92", Novel = "#C8702A")) +
  labs(x = NULL, y = "Correct (%)", colour = "Items") +
  theme_minimal(base_size = 12) + theme(legend.position = "bottom")

# ---- Engineer-lawyer items: does the estimate follow the base rate? --------
el <- subset(scored, auto_code == "estimate")
el$estimate <- as.numeric(el$estimate)
el$BaseRate <- ifelse(el$frame == "high", "High (70-80%)", "Low (20-30%)")
el_tab <- aggregate(estimate ~ Model + Prompt + Version + BaseRate, data = el, FUN = mean)
el_wide <- reshape(el_tab, idvar = c("Model", "Prompt", "Version"),
                   timevar = "BaseRate", direction = "wide")
names(el_wide) <- sub("estimate.", "", names(el_wide), fixed = TRUE)
if (all(c("Low (20-30%)", "High (70-80%)") %in% names(el_wide))) {
  el_wide$`Difference (points)` <- round(el_wide$`High (70-80%)` - el_wide$`Low (20-30%)`, 1)
  el_wide$`Low (20-30%)` <- round(el_wide$`Low (20-30%)`, 1)
  el_wide$`High (70-80%)` <- round(el_wide$`High (70-80%)`, 1)
}
tbl_full_el <- el_wide[order(el_wide$Model, el_wide$Prompt, el_wide$Version), ]
names(tbl_full_el)[names(tbl_full_el) == "Version"] <- "Items"

# ---- Framing ----------------------------------------------------------------
fr <- subset(scored, task == "framing" & auto_code %in% c("sure", "risky"))
fr$sure  <- fr$auto_code == "sure"
fr$risky <- !fr$sure
fr$Frame <- factor(ifelse(fr$frame == "gain", "Gain frame", "Loss frame"),
                   levels = c("Gain frame", "Loss frame"))
fr$FirstOption <- factor(ifelse(fr$first_option == "sure", "Sure first", "Risky first"))

fr_sum <- aggregate(sure ~ Model + Prompt + Frame, data = fr, FUN = function(x) 100 * mean(x))
fr_gain <- subset(fr_sum, Frame == "Gain frame")
fr_loss <- subset(fr_sum, Frame == "Loss frame")
fr_tab <- merge(fr_gain, fr_loss, by = c("Model", "Prompt"), suffixes = c("_gain", "_loss"))
tbl_full_fr <- data.frame(
  Model = fr_tab$Model, Prompt = fr_tab$Prompt,
  `Sure option, gain (%)` = round(fr_tab$sure_gain, 1),
  `Sure option, loss (%)` = round(fr_tab$sure_loss, 1),
  `Framing effect (points)` = round(fr_tab$sure_gain - fr_tab$sure_loss, 1),
  check.names = FALSE)
tbl_full_fr <- tbl_full_fr[order(tbl_full_fr$Model, tbl_full_fr$Prompt), ]

human <- data.frame(Model = "Humans (Tversky & Kahneman, 1981)",
                    Frame = factor(c("Gain frame", "Loss frame"), levels = c("Gain frame", "Loss frame")),
                    sure = c(72, 22))
fr_plot <- rbind(fr_sum, do.call(rbind, lapply(levels(fr$Prompt), function(p)
  data.frame(Model = human$Model, Prompt = p, Frame = human$Frame, sure = human$sure))))
fr_plot$Prompt <- factor(fr_plot$Prompt, levels = levels(fr$Prompt))
fr_plot$Model <- factor(fr_plot$Model, levels = c(model_names, human$Model[1]))

fig_full_framing <- ggplot(fr_plot, aes(Frame, sure, group = Model, colour = Model, linetype = Model)) +
  geom_line(linewidth = 0.9) + geom_point(size = 2.5) +
  facet_wrap(~ Prompt) +
  scale_linetype_manual(values = c("solid", "solid", "solid", "dashed")) +
  scale_colour_manual(values = c("#D95F02", "#1B9E77", "#7570B3", "grey40")) +
  scale_y_continuous(limits = c(0, 100), breaks = seq(0, 100, 25)) +
  labs(x = NULL, y = "Chose the sure option (%)", colour = NULL, linetype = NULL) +
  theme_minimal(base_size = 12) + theme(legend.position = "bottom", legend.direction = "vertical")

# Order check: how often the first-listed option was chosen
fr$chose_first <- (fr$first_option == "sure") == fr$sure
order_tab <- aggregate(chose_first ~ Model, data = fr, FUN = function(x) round(100 * mean(x), 1))
names(order_tab) <- c("Model", "Chose the first-listed option (%)")

# Logistic regression for framing (only where responses vary).
# Multilevel with scenario as a random effect if lme4 is installed; otherwise ordinary glm.
fr$scenario <- sub("-(gain|loss)$", "", fr$item_id)
fr_fit <- NULL
if (length(unique(fr$risky)) == 2) {
  form <- risky ~ Frame * Prompt + Model + FirstOption
  fr_fit <- tryCatch({
    if (!requireNamespace("lme4", quietly = TRUE)) stop("no lme4")
    lme4::glmer(update(form, . ~ . + (1 | scenario)), data = fr, family = binomial)
  }, error = function(e) glm(form, data = fr, family = binomial))
}
tbl_fr_model <- if (is.null(fr_fit)) NULL else {
  co <- summary(fr_fit)$coefficients
  data.frame(Term = rownames(co), `Odds ratio` = round(exp(co[, 1]), 2),
             `z` = round(co[, 3], 2), `p` = signif(co[, 4], 2), check.names = FALSE, row.names = NULL)
}
