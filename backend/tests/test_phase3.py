"""
Testes da Fase 3: round_timer, match_parser, frame_synthesizer.
Roda sem dependências externas.
Uso: cd backend && pytest tests/test_phase3.py -v
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services.round_timer import estimate_rounds, clamp_to_video, RoundWindow
from services.frame_synthesizer import synthesize_actions, pick_key_actions
from models.action import FrameAnalysis, SpikeStatus, RoundPhase


# ── RoundTimer ────────────────────────────────────────────────────────────────

class TestRoundTimer:
    def test_returns_correct_count(self):
        windows = estimate_rounds(video_duration_sec=2400, num_rounds=24)
        assert len(windows) == 24

    def test_round_numbers_are_sequential(self):
        windows = estimate_rounds(2400, 13)
        nums = [w.round_num for w in windows]
        assert nums == list(range(1, 14))

    def test_round_1_is_pistol(self):
        windows = estimate_rounds(2400, 24)
        assert windows[0].is_pistol is True

    def test_round_13_is_pistol(self):
        windows = estimate_rounds(2400, 24)
        assert windows[12].is_pistol is True

    def test_round_2_is_not_pistol(self):
        windows = estimate_rounds(2400, 24)
        assert windows[1].is_pistol is False

    def test_rounds_are_ordered_by_time(self):
        windows = estimate_rounds(2400, 24)
        starts = [w.start_sec for w in windows]
        assert starts == sorted(starts)

    def test_analysis_start_after_round_start(self):
        windows = estimate_rounds(2400, 24)
        for w in windows:
            assert w.analysis_start > w.start_sec

    def test_no_round_exceeds_video(self):
        duration = 1800.0
        windows = estimate_rounds(duration, 20)
        windows = clamp_to_video(windows, duration)
        for w in windows:
            assert w.end_sec <= duration

    def test_clamp_removes_out_of_bounds_rounds(self):
        # Vídeo muito curto — só cabe uns poucos rounds
        windows = estimate_rounds(300, 24)  # 5 min para 24 rounds
        clamped = clamp_to_video(windows, 300)
        assert len(clamped) < 24

    def test_overtime_rounds_flagged(self):
        windows = estimate_rounds(3000, 28)
        ot_rounds = [w for w in windows if w.is_overtime]
        assert len(ot_rounds) == 4

    def test_no_overtime_in_normal_game(self):
        windows = estimate_rounds(2400, 24)
        ot_rounds = [w for w in windows if w.is_overtime]
        assert len(ot_rounds) == 0

    def test_analysis_start_after_buy_phase(self):
        windows = estimate_rounds(2400, 24)
        for w in windows:
            # analysis_start deve ser pelo menos alguns segundos após o início
            assert w.analysis_start >= w.start_sec + 10


# ── MatchParser ───────────────────────────────────────────────────────────────

class TestMatchParser:
    def _make_api_response(self, num_rounds: int = 3, player_team: str = "red"):
        puuid = "test-puuid-123"
        rounds = []
        for i in range(num_rounds):
            rounds.append({
                "winning_team": player_team if i % 2 == 0 else ("blue" if player_team == "red" else "red"),
                "end_type": "Elimination",
                "player_stats": [{
                    "player_puuid": puuid,
                    "kills": 2,
                    "assists": 0,
                    "damage": [{"damage": 150}],
                    "economy": {
                        "loadout_value": 3900,
                        "remaining": 2100,
                        "spent": 3900,
                        "weapon": {"name": "Vandal"},
                        "armor": {"name": "Heavy Shields"},
                    }
                }]
            })
        return {
            "data": {
                "metadata": {"matchid": "match-001", "map": "Ascent", "mode": "Competitive", "started_at": 0},
                "players": {"all_players": [
                    {"puuid": puuid, "name": "TestPlayer", "tag": "BR1", "team": player_team}
                ]},
                "teams": {"red": {"rounds_won": 13}, "blue": {"rounds_won": 5}},
                "rounds": rounds,
            }
        }

    def test_parse_match_returns_correct_round_count(self):
        from services.match_parser import parse_match
        resp = self._make_api_response(num_rounds=5)
        meta = parse_match(resp, "test-puuid-123")
        assert len(meta.rounds) == 5

    def test_map_name_extracted(self):
        from services.match_parser import parse_match
        resp = self._make_api_response()
        meta = parse_match(resp, "test-puuid-123")
        assert meta.map_name == "Ascent"

    def test_round_1_is_attack_for_red(self):
        from services.match_parser import parse_match
        resp = self._make_api_response(player_team="red")
        meta = parse_match(resp, "test-puuid-123")
        assert meta.rounds[0].side == "attack"

    def test_round_1_is_defense_for_blue(self):
        from services.match_parser import parse_match
        resp = self._make_api_response(player_team="blue")
        meta = parse_match(resp, "test-puuid-123")
        assert meta.rounds[0].side == "defense"

    def test_loadout_value_extracted(self):
        from services.match_parser import parse_match
        resp = self._make_api_response()
        meta = parse_match(resp, "test-puuid-123")
        assert meta.rounds[0].loadout_value == 3900

    def test_weapon_name_extracted(self):
        from services.match_parser import parse_match
        resp = self._make_api_response()
        meta = parse_match(resp, "test-puuid-123")
        assert meta.rounds[0].weapon_name == "Vandal"

    def test_economy_classified_as_full_buy(self):
        from services.match_parser import parse_match
        resp = self._make_api_response()
        meta = parse_match(resp, "test-puuid-123")
        # Spent 3900 → full_buy
        assert meta.rounds[1].economy_type == "full_buy"  # round 2 (não pistol)

    def test_round_1_is_pistol(self):
        from services.match_parser import parse_match
        resp = self._make_api_response(num_rounds=5)
        meta = parse_match(resp, "test-puuid-123")
        assert meta.rounds[0].economy_type == "pistol"

    def test_get_player_puuid(self):
        from services.match_parser import get_player_puuid
        resp = self._make_api_response()
        puuid = get_player_puuid(resp, "TestPlayer", "BR1")
        assert puuid == "test-puuid-123"

    def test_get_player_puuid_not_found(self):
        from services.match_parser import get_player_puuid
        resp = self._make_api_response()
        puuid = get_player_puuid(resp, "WrongName", "000")
        assert puuid == ""


# ── FrameSynthesizer ──────────────────────────────────────────────────────────

def make_frame(action_type: str = "peek", hp: int = 100, utility: str = None) -> FrameAnalysis:
    return FrameAnalysis(
        player_position="B site",
        action_type=action_type,
        action_detail=f"{action_type} teste",
        hp_visible=hp,
        utility_used_now=utility,
        enemies_visible=1,
        spike_status=SpikeStatus.NONE,
        round_phase=RoundPhase.MID,
    )


class TestFrameSynthesizer:
    def test_empty_frames_returns_empty(self):
        actions = synthesize_actions([], 1, "attack", "full_buy", 3900, "Jett", "Vandal")
        assert actions == []

    def test_single_frame_creates_one_action(self):
        frames = [make_frame("peek")]
        actions = synthesize_actions(frames, 1, "attack", "full_buy", 3900, "Jett", "Vandal")
        assert len(actions) == 1

    def test_consecutive_same_type_merged(self):
        frames = [make_frame("peek")] * 5
        actions = synthesize_actions(frames, 1, "attack", "full_buy", 3900, "Jett", "Vandal")
        assert len(actions) == 1

    def test_different_types_create_multiple_actions(self):
        frames = [make_frame("peek")] * 3 + [make_frame("use_utility")] * 2 + [make_frame("hold")] * 2
        actions = synthesize_actions(frames, 1, "attack", "full_buy", 3900, "Jett", "Vandal")
        assert len(actions) == 3

    def test_hp_uses_minimum_in_group(self):
        frames = [make_frame("peek", hp=100), make_frame("peek", hp=40), make_frame("peek", hp=80)]
        actions = synthesize_actions(frames, 1, "attack", "full_buy", 3900, "Jett", "Vandal")
        assert actions[0].hp_at_moment == 40

    def test_utility_propagated_from_first_occurrence(self):
        frames = [
            make_frame("peek", utility=None),
            make_frame("peek", utility="flash_grenade"),
            make_frame("peek", utility=None),
        ]
        actions = synthesize_actions(frames, 1, "attack", "full_buy", 3900, "Jett", "Vandal")
        assert actions[0].utility_state == "flash_grenade"

    def test_action_has_correct_round_num(self):
        frames = [make_frame("hold")]
        actions = synthesize_actions(frames, 5, "attack", "full_buy", 3900, "Jett", "Vandal")
        assert actions[0].round_num == 5

    def test_action_side_set_correctly(self):
        frames = [make_frame("peek")]
        actions = synthesize_actions(frames, 1, "defense", "full_buy", 3900, "Jett", "Vandal")
        assert actions[0].side == "defense"

    def test_economy_propagated(self):
        frames = [make_frame("buy")]
        actions = synthesize_actions(frames, 1, "attack", "eco", 500, "Jett", "Classic")
        assert actions[0].economy == "eco"
        assert actions[0].loadout_value == 500

    def test_pick_key_actions_prefers_peek(self):
        from models.action import Action
        import asyncio
        frames_peek    = [make_frame("peek")] * 2
        frames_utility = [make_frame("use_utility")] * 2
        frames_idle    = [make_frame("idle")] * 3
        all_frames = frames_idle + frames_utility + frames_peek
        actions = synthesize_actions(all_frames, 1, "attack", "full_buy", 3900, "Jett", "Vandal")
        key = pick_key_actions(actions, max_actions=1)
        assert key[0].action_type == "peek"

    def test_pick_key_actions_respects_max(self):
        frames = (
            [make_frame("peek")] * 2
            + [make_frame("use_utility")] * 2
            + [make_frame("hold")] * 2
            + [make_frame("rotate")] * 2
            + [make_frame("idle")] * 2
        )
        actions = synthesize_actions(frames, 1, "attack", "full_buy", 3900, "Jett", "Vandal")
        key = pick_key_actions(actions, max_actions=2)
        assert len(key) <= 2

    def test_timestamps_increase(self):
        frames = [make_frame("peek")] + [make_frame("hold")] + [make_frame("rotate")]
        actions = synthesize_actions(
            frames, 1, "attack", "full_buy", 3900, "Jett", "Vandal",
            frame_interval_sec=2.0, analysis_start_sec=30.0
        )
        timestamps = [a.timestamp_seconds for a in actions]
        assert timestamps == sorted(timestamps)
