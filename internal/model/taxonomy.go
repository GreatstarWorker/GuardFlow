package model

import "strings"

const (
	AttackTypeNormal    = "normal"
	AttackTypeUncertain = "attack_uncertain"
	AttackTypeUnknown   = "unknown_anomaly"
)

// NormalizeAttackType converts external and legacy labels to taxonomy keys.
func NormalizeAttackType(attackType string) string {
	value := strings.TrimSpace(attackType)
	if value == "" {
		return AttackTypeNormal
	}
	if value == AttackTypeNormal || IsAllowedAttackType(value) {
		return value
	}

	normalized := strings.ToLower(value)
	if normalized == AttackTypeNormal || IsAllowedAttackType(normalized) {
		return normalized
	}

	switch normalized {
	case "attack", "known_attack", "suspect_attack":
		return AttackTypeUncertain
	case "unknown", "unknown_suspect":
		return AttackTypeUnknown
	default:
		return AttackTypeUncertain
	}
}

func NormalizeInferResult(result InferResult) InferResult {
	result.AttackType = NormalizeAttackType(result.AttackType)
	if !result.IsAlerting() || result.AttackType != AttackTypeNormal {
		return result
	}

	switch strings.TrimSpace(strings.ToLower(result.FinalDecision)) {
	case "known_attack", "suspect_attack":
		result.AttackType = AttackTypeUncertain
	case "unknown_suspect":
		result.AttackType = AttackTypeUnknown
	}
	return result
}
