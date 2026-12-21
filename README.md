# android_device_sharp_rome_sprout
Device tree for the Sharp Android One S3 (S3-SH, rome_sprout) for LineageOS 18.1

## Recovery bring-up

S2021 の boot_b.img と同じディレクトリに odm_b.img を置き、debugfs がある環境で実行する。
別の場所にある場合は第2引数で odm_b.img を指定する。

```bash
./extract-files.sh /path/to/boot_b.img
python3 -B tools/test_boot.py /path/to/boot_b.img
```

prebuilt/ は Git 管理外。純正比較用 kernel.gz-dtb と Recovery 用 recovery-kernel.gz-dtb
を分ける。後者は展開後の skip_initramfs を want_initramfs に変更し、連結 DTB を維持する。
純正署名付き synaptics_ts.ko は ramdisk の /lib/modules に置き、初期の init で読み込む。
fs 時の insmod は SELinux の sys_module 拒否で失敗したため廃止。modules.dep はこの署名済み単体モジュール用。
手動ロードと初期 init による自動ロードの両方でタッチ操作を実機確認済み。
2026-12-21 のローカル再パック版 recovery-touch-first-stage.img で ADB 接続も確認した。

### ビルドと書き出し

android_local_manifests/scripts/build-recovery.sh が bootimage 生成後に以下を実行する。
出力先には新しいパスを指定する。直接 m bootimage した時点では共通の USB 設定が残っている。

```bash
python3 -B tools/recovery.py export /path/to/raw/boot.img /path/to/output/boot.img
python3 -B tools/boot.py check /path/to/output/boot.img
```

書き出し時に Lineage 18.1 の共通 init.rc のハッシュを検査し、legacy USB の設定を
recovery/usb.rc に置き換える。FunctionFS は ADB 専用で nonblocking_ffs を無効化。
準備完了後に android0/unlocked、enable を順に設定する。ADB 認証は維持する。
fastbootd は対象外。ブートローダーから fastboot boot でのみ検証する。
共通 init.rc が変わった場合は差分を確認して tools/recovery.py の変換とハッシュを更新する。

初回ビルド 20261221-044809 を使うローカル検査は以下。新しいソースのビルドは行わない。

```bash
python3 -B tools/test_recovery.py /path/to/20261221-044809/boot.img
```

初期実装は lineage_rome_sprout-userdebug の bootimage 専用。
独立した recovery.img、通常OS、OTA、userdata 復号は対象外。


## 実機で起動できた一時起動用イメージ

2026-12-21、S3-SH の実機で Lineage Recovery の起動を確認。
初回ビルド 20261221-044809 の boot.img はそのままでは純正OSへ復帰した。
以下の手順で展開後のカーネル引数名を skip_initramfs から want_initramfs に変更したコピーで成功した。
この手順は特定のSHA-256の元イメージに限定している。DTBとramdiskは保持する。

```bash
python3 tools/ramdisk_test.py /path/to/boot.img --create-local recovery-ramdisk-test.img
python3 tools/ramdisk_test.py /path/to/boot.img --verify recovery-ramdisk-test.img
```

実機試験用のコピーは fastboot boot 専用。端末への書き込みや通常起動用bootへの流用は行わない。

## Phase 2　通常OSのsystemimage検査用ターゲット

`lineage_rome_sprout_system-userdebug` は純正S2021 vendor/odm/oemとの互換性検査用。
通常起動の fstab は純正 /vendor/etc/fstab.qcom と DT を再利用する。
normal/ の設定はこの製品に限る。追加のカーネルやbootは生成しない。
通常OSを端末に書き込む手順は含まない。純正の検証鍵だけでは自作systemの信頼経路は成立しない。

リポジトリの親ディレクトリで次を実行する。抽出には S2021 の boot_b.img と odm_b.img が必要。
事前検査は system_b.img、vendor_b.img、oem_b.img と roms の解析結果も使用する。

```bash
dump=S3SH-Slot-B-20261221-111256-711-S2021
dev=android_device_sharp_rome_sprout
"$dev/extract-files.sh" "$dump/boot_b.img"
python3 -B "$dev/tools/check_system.py" "$dump"
python3 -B roms/s3-sh/chatgpt/tools/audit-stock-elf.py "$dump"
```

check_system.py は任意の `--source /path/to/lineage` で FCM 2〜5 と
system/sepolicy/private/compat/29.0/29.0.cil の静的比較も行う。
新しいソース同期は不要。初回ビルド時のファイルだけでも比較できる。

通常OSの生成には android_local_manifests/scripts/run-gcp.sh --system を使用する。
起動承認済みの e2-standard-16 Spot でのみ実行する。ビルドホスト側では
build-recovery.sh system が専用 OUT_DIR を設定し、normal/verity-key.patch を
build/make に一時適用してから lunch と m systemimage を実行する。
標準の verity_key モジュールに S2021 公開鍵を指定し、生成後に一致を検査する。
パッチなしで直接 m systemimage を実行すると標準モジュールの鍵が使われる。
初回は製品の読み込みまで成功し、規則重複で停止。修正後のビルドは未確認。
