#!/bin/bash
# to_mid.py のテスト(test_to_mid.py)を、外につながらない場所で、時間のかかるものを分けて同時に動かす。使い方: t.sh <ops/theoption のフォルダー> <python(pytest と websockets が入ったもの。3.11 と 3.12 で 1 回ずつ)>
# フォルダーには to_mid.py・to_mid.ps1・m.ps1・test_to_mid.py と、その日の運用の枝の to_short.py・to_live.py・to_sync.py などがいる。最後に「通った数」を足して出す(v0.1 は 59 個。落ちたものがあれば名前が出る)
H=$(cd "$(dirname "$0")" && pwd); F=$(cd "$1" && pwd)/test_to_mid.py; PY=$2; L=$(mktemp -d)
slow="test_pc_clock_corrected test_silent_line test_list_cut test_euro_up_looks test_check_while_the_market_is_closed test_off_file_from_before_the_window_still_leaves_a_reason test_unanswered_and_late test_whole_window_with_a_real_socket test_list_and_check test_closed_or_unreachable test_refusals_are_retried_until_the_limit test_low_payout_or_missing_product test_clock_and_late_start test_euro_up_only_after_a_fall test_opposite_leg_or_broken_table test_unknown_number test_stuck_values test_values_stamped_ahead test_trouble_while test_the_newest_message test_numbers_that test_power_cut"
run() { (cd /tmp && "$H/ns.sh" "$PY" -B -m pytest -q -p no:cacheprovider -k "$1" "$F" > "$L/$2.txt" 2>&1); }
i=0; for k in $slow; do i=$((i+1)); run $k $i & [ $((i%9)) = 0 ] && wait; done; run "not (${slow// / or })" rest & wait
grep -hE "^FAILED|^ERROR|^E " "$L"/*.txt; grep -hoE "[0-9]+ (passed|failed|error)" "$L"/*.txt | awk '{n[$2]+=$1} END {for (k in n) print k, n[k]}'
