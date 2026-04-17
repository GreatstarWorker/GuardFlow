package model

import "testing"

func TestNormalizeAttackTypeKeepsCanonicalKeys(t *testing.T) {
	for _, key := range []string{
		"ftp_bruteforce",
		"ssh_bruteforce",
		"dos_hulk",
		"ddos_hoic",
		"ddos_loic_http",
		"bot",
		"attack_uncertain",
		"unknown_anomaly",
	} {
		if got := NormalizeAttackType(key); got != key {
			t.Fatalf("expected %q to remain canonical, got %q", key, got)
		}
	}
}

func TestNormalizeAttackTypeMapsLegacyGenericKeys(t *testing.T) {
	cases := map[string]string{
		"Attack":          AttackTypeUncertain,
		"known_attack":    AttackTypeUncertain,
		"suspect_attack":  AttackTypeUncertain,
		"Unknown":         AttackTypeUnknown,
		"unknown_suspect": AttackTypeUnknown,
		"normal":          AttackTypeNormal,
		"":                AttackTypeNormal,
	}
	for input, expected := range cases {
		if got := NormalizeAttackType(input); got != expected {
			t.Fatalf("expected %q to normalize to %q, got %q", input, expected, got)
		}
	}
}

func TestNormalizeAttackTypeFallsBackForUnregisteredKey(t *testing.T) {
	if got := NormalizeAttackType("not_registered"); got != AttackTypeUncertain {
		t.Fatalf("expected unregistered key fallback, got %q", got)
	}
}

func TestNormalizeInferResultUsesFinalDecisionForAlertingNormalTypes(t *testing.T) {
	cases := []struct {
		name          string
		finalDecision string
		expected      string
	}{
		{name: "known attack", finalDecision: "known_attack", expected: AttackTypeUncertain},
		{name: "suspect attack", finalDecision: "suspect_attack", expected: AttackTypeUncertain},
		{name: "unknown suspect", finalDecision: "unknown_suspect", expected: AttackTypeUnknown},
	}

	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			result := NormalizeInferResult(InferResult{
				AttackType:    AttackTypeNormal,
				FinalDecision: tc.finalDecision,
				Action:        "alert",
			})
			if result.AttackType != tc.expected {
				t.Fatalf("expected %q, got %q", tc.expected, result.AttackType)
			}
		})
	}
}
