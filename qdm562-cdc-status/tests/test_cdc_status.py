# -*- coding: utf-8 -*-
"""Regression tests for qdm562-cdc-status (standard library only)."""
import contextlib
import importlib.util
import io
import json
import os
import tempfile
import unittest

SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(SKILL_DIR, "scripts", "cdc_status.py")
SPEC = importlib.util.spec_from_file_location("cdc_status", SCRIPT)
cdc = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(cdc)

TS = "[2026-12-12_19:43:52:337]"
TS2 = "[2026-12-12_19:43:53:337]"
TS_NB = "2026-12-12_19:43:52:337"
SAMPLES = {
    "cdctest": os.path.join(r"C:\Users\Jimmy.JIANG\Desktop", "cdctest.txt"),
    "cdctest1": os.path.join(r"C:\Users\Jimmy.JIANG\Desktop", "cdctest1.txt"),
    "sleepcdc9": os.path.join(r"C:\Users\Jimmy.JIANG\Desktop", "sleepcdc9.txt"),
    "BT1208": os.path.join(r"C:\Users\Jimmy.JIANG\Desktop", "BT1208.txt"),
}


def base_block(ecu=4, mqtt=3, gnss=2, ble=2, ota_flag=0, ota_status=0, step=0, code=0, signal="PWR:1 ACC:0 AUTO:0 CHGing:0 CHGDone: 1 OCB: 0,4VOUT: 0, Bat: 95, Volt: 409"):
    return [
        TS + f"Monitor [LCC]:ecu_mode:{ecu}",
        TS + f"Monitor Signal {signal}.",
        TS + f"Monitor Task monitor: {ecu}, mqtt: {mqtt}, gnss: {gnss}, BLE: {ble}, uartComm: 1, crypto_status: 4",
        TS + "Monitor BMS2.0: 0, BOOL: 0416, Heap: 850000, CPU: %30, FS: 250000, URL: 12 GNSS_FLAG: 1, poll: 1.",
        TS + f"Monitor OTA flag: {ota_flag}, IAP flag: 0, IAP convert: 0, OTA status: {ota_status}",
        TS + "Monitor mqtt upd: 0, CHG online: 0, TFT upd: 0, online: 0, send: 0 NB_INF_BOOL 0x802",
        TS + "Monitor Monitor set 0 bool 0",
        TS + f"Monitor Task step: {step}, code: {code}",
    ]


FIX_LINE = TS + (
    "LOC LOC_GNSS_FIX Mask: f, Fix:3 sig: 1 lat: 23.0253680 lon: 113.2412192, "
    "H: 57.500000, D: 9.789000, Sate use 32, Sata view: gp 12 - gb 16. HDOP: 0.470000"
)


class BaseCase(unittest.TestCase):
    def analyze(self, lines, name="sample.txt", raw=None):
        fd, path = tempfile.mkstemp(prefix="cdc_test_", suffix=".txt")
        os.close(fd)
        try:
            if raw is not None:
                with open(path, "wb") as f:
                    f.write(raw)
            else:
                with open(path, "w", encoding="utf-8", newline="\n") as f:
                    f.write("\n".join(lines) + "\n")
            res, analyzer = cdc.analyze_file(path)
            return res, analyzer
        finally:
            os.remove(path)

    def level(self, lines, key):
        res, _ = self.analyze(lines)
        return res["modules"][key]["level"]

    def facts(self, lines, key):
        res, _ = self.analyze(lines)
        return res["modules"][key]["facts"]


class TestSplitting(BaseCase):
    def test_dvr_header_and_glued_monitor(self):
        recs = cdc.split_body("Monitor: 0 0Monitor [LCC]:ecu_mode:4")
        self.assertEqual(recs[0][0], "DVR")
        self.assertEqual(recs[0][2], {"status5": 0, "auto_record": 0})
        self.assertEqual(recs[1][0], "Monitor")
        self.assertTrue(recs[1][1].startswith("Monitor [LCC]:ecu_mode:4"))

    def test_hexdump_glued_dynamic_calib(self):
        body = "34 9F 0A 00 00 00 00 00 00 00 DC 2C B7 B2 C6 C0 Dynamic Calib: Accel=9.9 mg, Gyro=0.2 dps, Accel_SD=0.0012, Gyro_SD=0.0336, Static_Delay=0"
        recs = cdc.split_body(body)
        self.assertEqual([r[0] for r in recs], ["HexDump", "DynamicCalib"])

    def test_ble_adv_set_glued_monitor(self):
        recs = cdc.split_body("ble_adv_set =0Monitor [LCC]:ecu_mode:4")
        self.assertEqual([r[0] for r in recs], ["BT", "Monitor"])

    def test_slot_state_inherits_previous_host_timestamp(self):
        lines = base_block() + [
            TS + "state: 0, PartID: 0, valid: 0, Localkey: , ttr: 0",
            "state: 0, PartID: 0, valid: 0, Localkey: , ttr: 0",
        ]
        res, a = self.analyze(lines)
        self.assertEqual(len(a.third_lines), 2)
        self.assertEqual(a.third_lines[1]["ts"], TS_NB)
        self.assertEqual(res["file"]["no_timestamp_lines"], 1)

    def test_file_debug_log_is_blefile_not_file(self):
        res, a = self.analyze([TS + "FILE_DEBUG_LOG ----- BLE FILE TRANSFER CRC CORRECT -----"])
        counts = {c["channel"]: c["count"] for c in res["debug_channels"]}
        self.assertEqual(counts.get("BLEFile"), 1)
        self.assertEqual(counts.get("File", 0), 0)

    def test_bracket_line_tags(self):
        res, a = self.analyze([
            TS + "[84][gnss_uart_init]:INFO: ik_gnss_uart_open baud=115200, ret:-2",
            TS + "[454][ik_gnss_task]:info: gnss_flag:0x1",
            TS + "[95][ik_read_file_size]:err: open cfg file fail",
        ])
        self.assertEqual(a.bracket_counts["gnss_uart_init"], 1)
        self.assertEqual(dict(a.gnss_uart_ret), {-2: 1})
        channels = {c["channel"]: c for c in res["debug_channels"]}
        self.assertEqual(channels["Bracket logs"]["count"], 3)
        # ret:-2 alone is not a GNSS failure
        self.assertNotEqual(res["modules"]["gnss"]["level"], "fail")


class TestEncodings(BaseCase):
    def test_gb18030_and_utf16(self):
        text = "\r\n".join(["[2026-12-12_19:43:52:337]Monitor [LCC]:ecu_mode:4", "[2026-12-12_19:43:52:337]中文尾部"]) + "\r\n"
        for enc, codec in (("gb18030", "gb18030"), ("utf-16", "utf-16"), ("utf-8-sig", "utf-8")):
            with self.subTest(enc=enc):
                res, _ = self.analyze(None, raw=text.encode(codec))
                self.assertEqual(res["modules"]["ecu"]["level"], "ok")
                self.assertTrue(res["file"]["encoding"].startswith(codec.split("-")[0]))
                self.assertEqual(len(res["unknown"]), 1)
                self.assertIn("中文尾部", res["unknown"][0]["ev"]["text"])


class TestPowerAndEcu(BaseCase):
    def test_volt_raw_unit_is_0_01v(self):
        res, _ = self.analyze(base_block(signal="PWR:1 ACC:0 AUTO:0 CHGing:0 CHGDone: 1 OCB: 0,4VOUT: 0, Bat: 94, Volt: 409"))
        m = res["modules"]["power"]
        self.assertEqual(m["level"], "ok")
        self.assertAlmostEqual(m["metrics"]["volt_min_v"], 4.09)
        self.assertEqual(m["metrics"]["latest"]["volt"], 409)
        self.assertEqual(m["metrics"]["latest"]["bat"], 94)

    def test_pwr_zero_warns(self):
        self.assertEqual(self.level(base_block(signal="PWR:0 ACC:0 AUTO:0 CHGing:0 CHGDone: 0 OCB: 0,4VOUT: 0, Bat: 80, Volt: 380"), "power"), "warn")

    def test_ecu_powersave_is_transient(self):
        res, _ = self.analyze(base_block(ecu=8))
        self.assertEqual(res["modules"]["ecu"]["level"], "transient")
        self.assertEqual(res["modules"]["ecu"]["facts"]["ecu_mode"], 8)


class TestMqtt(BaseCase):
    def test_rc4_connect_failure(self):
        lines = [
            TS + "Monitor [LCC]:ecu_mode:4",
            TS + "Monitor Task monitor: 4, mqtt: 1, gnss: 0, BLE: 0, uartComm: 1, crypto_status: 0",
            TS + "MQTT Return code from MQTT connect is 4",
            TS + "MQTT mqtt server connect failed 4",
            TS + "MQTT mqtt_connect mqtt_server_connect failed",
        ]
        res, _ = self.analyze(lines)
        m = res["modules"]["mqtt"]
        self.assertEqual(m["level"], "fail")
        self.assertEqual(m["metrics"]["connack_return_codes"], {"4": 1})
        self.assertTrue(m["facts"]["connect_failed"])

    def test_tcp_success_alone_not_connected(self):
        lines = [
            TS + "Monitor [LCC]:ecu_mode:4",
            TS + "Monitor Task monitor: 4, mqtt: 2, gnss: 0, BLE: 0, uartComm: 1, crypto_status: 0",
            TS + "MQTT mqtt server connect successfully",
            TS + "MQTT MQTT_STATE_CLOSED register successfully.",
        ]
        res, _ = self.analyze(lines)
        self.assertEqual(res["modules"]["mqtt"]["facts"]["mqtt_state"], 2)
        self.assertNotEqual(res["modules"]["mqtt"]["level"], "ok")

    def test_connected_state_ok(self):
        res, _ = self.analyze(base_block(mqtt=3) + [TS + "MQTT mqtt publish 1, 02 data successfully: 0."])
        m = res["modules"]["mqtt"]
        self.assertEqual(m["level"], "ok")
        self.assertEqual(m["facts"]["mqtt_state"], 3)
        self.assertEqual(m["metrics"]["publish_success"], 1)


class TestGnss(BaseCase):
    def test_scan_is_transient_not_fix(self):
        res, _ = self.analyze(base_block(gnss=1) + [TS + "LOC >>>>>>>>>>>Ignore GNSS: 45 $GNGGA,... "])
        m = res["modules"]["gnss"]
        self.assertEqual(m["level"], "transient")
        self.assertFalse(m["facts"]["fix"])
        self.assertGreater(m["metrics"]["ignore_gnss_lines"], 0)

    def test_fix_without_detail_warns(self):
        res, _ = self.analyze(base_block(gnss=2))
        self.assertEqual(res["modules"]["gnss"]["level"], "warn")
        self.assertFalse(res["modules"]["gnss"]["facts"]["fix"])

    def test_fix_with_detail_ok(self):
        res, _ = self.analyze(base_block(gnss=2) + [FIX_LINE])
        m = res["modules"]["gnss"]
        self.assertEqual(m["level"], "ok")
        self.assertTrue(m["facts"]["fix"])
        self.assertEqual(m["metrics"]["fix_detail_lines"], 1)
        self.assertAlmostEqual(m["metrics"]["fix_latest"]["lat"], 23.025368)
        self.assertEqual(m["metrics"]["fix_latest"]["gp_view"], 12)
        self.assertEqual(m["metrics"]["fix_latest"]["gb_view"], 16)

    def test_latest_naked_timeout_after_fix_fails(self):
        lines = base_block(gnss=1) + [FIX_LINE, TS + "nmea output timeout!!!"]
        res, _ = self.analyze(lines)
        self.assertEqual(res["modules"]["gnss"]["level"], "fail")

    def test_naked_timeout_before_fix_recovers(self):
        lines = base_block(gnss=2) + [TS + "nmea output timeout!!!", TS2 + FIX_LINE[len(TS):]]
        res, _ = self.analyze(lines)
        self.assertEqual(res["modules"]["gnss"]["level"], "ok")


class TestBt(BaseCase):
    AUTH_IDLE = TS + "BT auth[0],conn st[0x10],crypt st[0],unlock en[0],br rssi rt[0],br rssi ref[0],le rssi rt[0],le rssi ref[0], user_index[0], ver:0766"
    AUTH_CONN = TS + "BT auth[1],conn st[0x09],crypt st[4],unlock en[1],br rssi rt[-50],br rssi ref[-55],le rssi rt[0],le rssi ref[0], user_index[1], ver:0767"

    def test_opened_advertising_not_connected(self):
        res, _ = self.analyze(base_block(ble=2) + [self.AUTH_IDLE])
        m = res["modules"]["bt"]
        self.assertEqual(m["level"], "ok")
        self.assertFalse(m["facts"]["bt_connected"])
        self.assertEqual(m["facts"]["conn_status"], 0x10)
        self.assertEqual(m["metrics"]["bt_task_state_latest"], 2)

    def test_connected_bits(self):
        res, _ = self.analyze(base_block(ble=2) + [self.AUTH_CONN])
        m = res["modules"]["bt"]
        self.assertEqual(m["level"], "ok")
        self.assertTrue(m["facts"]["bt_connected"])
        self.assertTrue(m["facts"]["bt_unlock_allowed"])

    def test_bt_reboot_warns(self):
        res, _ = self.analyze(base_block(ble=2) + [self.AUTH_IDLE, TS + "BT bt_reboot reason:06, time:18446744073709543897"])
        m = res["modules"]["bt"]
        self.assertEqual(m["level"], "warn")
        self.assertEqual(m["metrics"]["bt_reboot_count"], 1)
        self.assertEqual(m["metrics"]["bt_reboot_reasons"], {"06": 1})

    def test_ble_closed_warns(self):
        res, _ = self.analyze(base_block(ble=0))
        self.assertEqual(res["modules"]["bt"]["level"], "warn")
        self.assertEqual(res["modules"]["bt"]["facts"]["bt_task_state"], 0)


class TestUartBmsVoice(BaseCase):
    def test_uart_open_and_aa55(self):
        res, _ = self.analyze(base_block() + [TS + "_5AA5 Receive 5AA5 cmd:len:12,src:1,dst:2,cmd:4,index:0,data:00"])
        self.assertEqual(res["modules"]["uart"]["level"], "ok")
        self.assertEqual(res["modules"]["uart"]["facts"]["uart_state"], 1)
        self.assertEqual(res["modules"]["uart"]["metrics"]["latest_uartComm"], 1)
        self.assertEqual(res["modules"]["uart"]["metrics"]["aa55_receive_count"], 1)
        counts = {c["channel"]: c["count"] for c in res["debug_channels"]}
        self.assertEqual(counts.get("_5AA5"), 1)

    def test_bms_without_alarm_is_unknown(self):
        res, _ = self.analyze(base_block())
        self.assertEqual(res["modules"]["bms"]["level"], "unknown")
        self.assertIsNone(res["modules"]["bms"]["facts"]["bms_alarm"])

    def test_voice_timeout_fail_and_match_info(self):
        res, _ = self.analyze([TS + "Monitor VOICESEND_CODE_TIMEOUT"])
        self.assertEqual(res["modules"]["voice"]["level"], "fail")
        self.assertTrue(res["modules"]["voice"]["facts"]["voice_error"])
        res, _ = self.analyze([TS + "Monitor Voices match: 0, 0, 0, 0"])
        self.assertEqual(res["modules"]["voice"]["level"], "info")


class TestTire(BaseCase):
    def tire_lines(self, mac, scan, status):
        return [
            TS + f"Monitor TIREPRESS bt: 1 mac: {mac}  scan: {scan}",
            TS + "Monitor RT press: 0102, temp: 2828",
            TS + f"Monitor status: {status}, high: 0000, low: 0000",
            TS + "Monitor COUNT: 0001",
        ]

    def test_unbound_idle(self):
        res, _ = self.analyze(base_block() + self.tire_lines(0, 0, "0000"))
        m = res["modules"]["tire"]
        self.assertEqual(m["level"], "idle")
        self.assertEqual(m["facts"], {"tire_bound": False, "tire_alarm": False})

    def test_unbound_scanning_transient(self):
        res, _ = self.analyze(base_block() + self.tire_lines(0, 1, "0000"))
        self.assertEqual(res["modules"]["tire"]["level"], "transient")

    def test_bound_no_alarm_ok(self):
        res, _ = self.analyze(base_block() + self.tire_lines(1, 1, "0101"))
        m = res["modules"]["tire"]
        self.assertEqual(m["level"], "ok")
        self.assertTrue(m["facts"]["tire_bound"])
        self.assertFalse(m["facts"]["tire_alarm"])

    def test_alarm_bits_front_and_rear_warn(self):
        # 0x01 is BONDED and must be ignored; every other bit in either byte is an alarm.
        for status in ("0200", "0400", "0800", "1000", "2000", "4000", "0002", "0004", "0008", "0010", "0020", "0040"):
            with self.subTest(status=status):
                res, _ = self.analyze(base_block() + self.tire_lines(1, 1, status))
                m = res["modules"]["tire"]
                self.assertEqual(m["level"], "warn")
                self.assertTrue(m["facts"]["tire_alarm"])


class TestThirdParty(BaseCase):
    def snap(self, last_state="state: 0, PartID: 0, valid: 0, Localkey: , ttr: 0", n=10):
        lines = [TS + "state: 0, PartID: 0, valid: 0, Localkey: , ttr: 0"] * (n - 1)
        lines.append(TS + last_state)
        return lines

    def test_all_idle(self):
        res, _ = self.analyze(base_block() + self.snap())
        m = res["modules"]["third_party"]
        self.assertEqual(m["level"], "idle")
        self.assertTrue(m["facts"]["third_party_all_idle"])

    def test_partial_group_not_counted(self):
        res, _ = self.analyze(base_block() + self.snap(n=5))
        self.assertEqual(res["modules"]["third_party"]["level"], "unknown")

    def test_busy_transient(self):
        res, _ = self.analyze(base_block() + self.snap("state: 1, PartID: 1, valid: 1, Localkey: abc, ttr: 0"))
        m = res["modules"]["third_party"]
        self.assertEqual(m["level"], "transient")
        self.assertFalse(m["facts"]["third_party_all_idle"])

    def test_bound_ok(self):
        res, _ = self.analyze(base_block() + self.snap("state: 0, PartID: 1, valid: 1, Localkey: abc, ttr: 3"))
        m = res["modules"]["third_party"]
        self.assertEqual(m["level"], "ok")
        self.assertFalse(m["facts"]["third_party_all_idle"])


class TestImu(BaseCase):
    def test_dynamic_calib_only_transient_then_done_ok(self):
        calib = TS + "Dynamic Calib: Accel=9.9 mg, Gyro=0.2 dps, Accel_SD=0.0012, Gyro_SD=0.0336, Static_Delay=0"
        res, _ = self.analyze(base_block() + [calib])
        self.assertEqual(res["modules"]["imu"]["level"], "transient")
        res, _ = self.analyze(base_block() + [calib, TS + "Dynamic calibration done: offset=0.000276,-0.002357,-0.002007 rps"])
        m = res["modules"]["imu"]
        self.assertEqual(m["level"], "ok")
        self.assertTrue(m["facts"]["imu_calibrated"])
        self.assertEqual(m["metrics"]["dynamic_calib_prints"], 1)
        self.assertEqual(m["metrics"]["dynamic_calibration_done_count"], 1)

    def test_store_fail_warns(self):
        res, _ = self.analyze(base_block() + [TS + "ql_securedata_store(bd) fail: 12 ret: -1"])
        self.assertEqual(res["modules"]["imu"]["level"], "warn")
        self.assertFalse(res["modules"]["imu"]["facts"]["imu_ok"])

    def test_chip_none_default_not_failure(self):
        res, _ = self.analyze(base_block() + [TS + "[LSM6DS] init: get_chip_type=3, LSM6DS_CHIP_NONE=0"])
        self.assertNotEqual(res["modules"]["imu"]["level"], "warn")
        self.assertEqual(res["modules"]["imu"]["level"], "info")


class TestOta(BaseCase):
    def test_all_zero_idle_ok(self):
        res, _ = self.analyze(base_block())
        m = res["modules"]["ota"]
        self.assertEqual(m["level"], "ok")
        self.assertFalse(m["facts"]["ota_active"])

    def test_active_with_fail_is_fail(self):
        res, _ = self.analyze(base_block(ota_flag=1, ota_status="0x10") + [TS + "OTA Check IAP: 3, xxx fail"])
        m = res["modules"]["ota"]
        self.assertEqual(m["level"], "fail")
        self.assertTrue(m["facts"]["ota_active"])

    def test_over_is_not_error(self):
        res, _ = self.analyze(base_block(ota_flag=1, ota_status="0x10") + [TS + "OTA <-- //OTA DIS OVER"])
        m = res["modules"]["ota"]
        self.assertEqual(m["level"], "transient")
        self.assertEqual(m["metrics"]["ota_errors_count"], 0)

    def test_send_fail_not_treated_as_ota_error(self):
        res, _ = self.analyze(base_block(ota_flag=1, ota_status="0x10") + [TS + "Monitor send fail"])
        m = res["modules"]["ota"]
        self.assertEqual(m["level"], "transient")
        self.assertEqual(m["metrics"]["ota_errors_count"], 0)


class TestFileTransfer(BaseCase):
    def test_idle_done_active_timeout_reack(self):
        cases = [
            (0, 0, "ok", False),
            (4, 0, "ok", True),
            (2, 0, "transient", False),
            (1, 0x10, "transient", False),
            (0, 0x12, "fail", False),
        ]
        for step, code, level, done in cases:
            with self.subTest(step=step, code=code):
                res, _ = self.analyze(base_block(step=step, code=code))
                m = res["modules"]["file_transfer"]
                self.assertEqual(m["level"], level)
                if level == "ok":
                    self.assertEqual(bool(m["facts"].get("file_done")), done)

    def test_file_fwrite_failed_warns_with_task_step(self):
        res, _ = self.analyze(base_block() + [TS + "File fwrite file: C:/x failed, code: -1."])
        m = res["modules"]["file_transfer"]
        self.assertEqual(m["level"], "warn")
        self.assertEqual(m["metrics"]["fwrite_failed"], 1)

    def test_truncated_fwrite_variant(self):
        res, _ = self.analyze(base_block() + [TS + "File fwrite file: C:/x failed code: -5."])
        self.assertEqual(res["modules"]["file_transfer"]["metrics"]["fwrite_failed"], 1)

    def test_file_fread_failed_warns(self):
        res, _ = self.analyze(base_block() + [TS + "File fread file: C:/x failed code: -1."])
        self.assertEqual(res["modules"]["file_transfer"]["level"], "warn")
        self.assertEqual(res["modules"]["file_transfer"]["metrics"]["fread_failed"], 1)

    def test_fopen_failed_alone_is_prelude_not_failure(self):
        res, _ = self.analyze(base_block() + [TS + "File fopen file: C:/imu_data failed."])
        self.assertEqual(res["modules"]["file_transfer"]["level"], "ok")
        self.assertEqual(len(res["prelude"]["fopen_failed_paths"]), 1)

    def test_fwrite_without_task_step_fails(self):
        res, _ = self.analyze([TS + "File fwrite file: C:/x failed, code: -1."])
        self.assertEqual(res["modules"]["file_transfer"]["level"], "fail")

    def test_ble_file_crc_error_without_task_step_fails(self):
        res, _ = self.analyze([TS + "FILE_DEBUG_LOG ----- BLE FILE TRANSFER CRC FAILED -----"])
        self.assertEqual(res["modules"]["file_transfer"]["level"], "fail")
        self.assertEqual(res["prelude"]["ble_file_debug_errors"][0][0], TS_NB)

    def test_ble_file_crc_error_with_idle_task_step_warns(self):
        res, _ = self.analyze(base_block() + [TS + "FILE_DEBUG_LOG ----- BLE FILE TRANSFER CRC FAILED -----"])
        self.assertEqual(res["modules"]["file_transfer"]["level"], "warn")


class TestDebugSwitches(BaseCase):
    def test_enable_disable_and_diable_alias(self):
        res, _ = self.analyze([
            TS + "12,OTA_DEBUG_ENABLE",
            TS + "12,OTA_DEBUG_DISABLE",
            TS + "12,IOV_DEBUG_DIABLE",
            TS + "12,ODM_NTC_SNYC",
            TS + "12,UNKNOWN_CMD",
        ])
        pre = res["prelude"]
        self.assertEqual([s["channel"] + ":" + s["action"] for s in pre["debug_switch_states"]], ["OTA:on", "OTA:off", "IOV:off"])
        texts = [c["text"] for c in pre["debug_switch_commands"]]
        self.assertTrue(any("OTA_DEBUG_ENABLE" in t for t in texts))
        self.assertTrue(any("ODM_NTC_SNYC" in t for t in texts))
        self.assertTrue(res["unknown"])

    def test_debug_defaults_and_blefile_documented(self):
        res, _ = self.analyze(base_block())
        channels = {c["channel"]: c for c in res["debug_channels"]}
        self.assertEqual(channels["Monitor"]["count"], 8)
        self.assertIn("FILE_DEBUG_LOG", channels["BLEFile"]["default"])
        self.assertIn("默认关", channels["GNSS"]["default"])
        self.assertFalse(channels["OTA"]["seen_in_log"])


class TestExpectations(BaseCase):
    def test_alias_and_facts(self):
        extra = [
            TS + "Monitor TIREPRESS bt: 1 mac: 0  scan: 0",
            TS + "Monitor RT press: 0000, temp: 2828",
            TS + "Monitor status: 0000, high: 0000, low: 0000",
            TS + "Monitor COUNT: 0000",
        ] + [TS + "state: 0, PartID: 0, valid: 0, Localkey: , ttr: 0"] * 10
        res, _ = self.analyze(base_block(step=0, code=0) + extra)
        mods = res["modules"]
        checks = cdc.check_expectations(mods, ["file=idle", "mqtt=connected", "gnss=not_failed", "power=main_present", "ecu=fast", "tire=unbound", "third_party=all_idle"])
        self.assertTrue(all(c["met"] for c in checks), checks)
        res, _ = self.analyze([TS + "Monitor [LCC]:ecu_mode:4", TS + "Monitor Task step: 0, code: 0"])
        checks = cdc.check_expectations(res["modules"], ["file=idle", "file_transfer=file_step=0"])
        self.assertTrue(all(c["met"] for c in checks), checks)
        checks = cdc.check_expectations(res["modules"], ["mqtt=connected"])
        self.assertFalse(checks[0]["met"])


class TestCli(BaseCase):
    def write_lines(self, lines):
        fd, path = tempfile.mkstemp(prefix="cdc_cli_", suffix=".txt")
        os.close(fd)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(lines) + "\n")
        return path

    def run_cli(self, argv):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            rc = cdc.main(argv)
        return rc, buf.getvalue()

    def test_returns(self):
        bad = self.write_lines([TS + "Monitor Task step: 0, code: 18"])
        ok_path = self.write_lines(base_block())
        out_json = tempfile.mktemp(prefix="cdc_cli_", suffix=".json")
        out_focus = tempfile.mktemp(prefix="cdc_cli_focus_", suffix=".json")
        try:
            self.assertEqual(self.run_cli([bad])[0], 0)
            self.assertEqual(self.run_cli([bad, "--strict"])[0], 1)
            self.assertEqual(self.run_cli([bad, "--strict", "--expect", "file=idle"])[0], 1)
            self.assertEqual(self.run_cli([ok_path, "--strict", "--expect", "file=idle", "--expect", "mqtt=connected"])[0], 0)
            self.assertEqual(self.run_cli([os.path.join(tempfile.gettempdir(), "no_such_cdc_file_xyz.txt")])[0], 2)
            rc, out = self.run_cli([ok_path, "--json", "--focus", "file", "-o", out_json])
            self.assertEqual(rc, 0)
            self.assertEqual(out, "")
            with open(out_json, encoding="utf-8") as f:
                data = json.load(f)
            self.assertEqual(list(data["modules"].keys()), ["file_transfer"])
            self.assertIn("file_transfer", data["summary"]["order"])
            rc, out = self.run_cli([ok_path, "--focus", "file_transfer", "--json", "-o", out_focus])
            with open(out_focus, encoding="utf-8") as f:
                self.assertEqual(list(json.load(f)["modules"].keys()), ["file_transfer"])
            rc, out = self.run_cli([ok_path, "--no-timeline", "--json", "-o", out_json])
            with open(out_json, encoding="utf-8") as f:
                self.assertNotIn("extra_timeline", json.load(f))
        finally:
            for p in (bad, ok_path, out_json, out_focus):
                if p and os.path.exists(p):
                    os.remove(p)


@unittest.skipUnless(all(os.path.exists(p) for p in SAMPLES.values()), "真实样例日志不在本机")
class TestRealSamples(BaseCase):
    @classmethod
    def setUpClass(cls):
        cls.res = {}
        for name, path in SAMPLES.items():
            res, _ = cdc.analyze_file(path)
            cls.res[name] = res

    def test_levels_and_encoding(self):
        expect = {
            "cdctest": {"encoding": "gb18030", "ecu": "ok", "power": "ok", "mqtt": "fail", "gnss": "transient", "bt": "warn", "uart": "ok", "bms": "unknown", "tire": "idle", "ota": "ok", "file_transfer": "ok", "imu": "ok", "third_party": "idle", "voice": "unknown"},
            "cdctest1": {"encoding": "utf-8", "ecu": "transient", "power": "ok", "mqtt": "fail", "gnss": "transient", "bt": "warn", "uart": "ok", "bms": "unknown", "tire": "idle", "ota": "ok", "file_transfer": "ok", "imu": "ok", "third_party": "idle", "voice": "unknown"},
            "sleepcdc9": {"encoding": "utf-8", "ecu": "ok", "power": "ok", "mqtt": "ok", "gnss": "ok", "bt": "warn", "uart": "ok", "bms": "unknown", "tire": "idle", "ota": "ok", "file_transfer": "ok", "imu": "ok", "third_party": "idle", "voice": "info"},
            "BT1208": {"encoding": "utf-8", "ecu": "ok", "power": "ok", "mqtt": "ok", "gnss": "ok", "bt": "warn", "uart": "ok", "bms": "unknown", "tire": "idle", "ota": "ok", "file_transfer": "ok", "imu": "ok", "third_party": "idle", "voice": "info"},
        }
        for name, r in self.res.items():
            self.assertEqual(r["file"]["encoding"], expect[name]["encoding"], name)
            for key, level in expect[name].items():
                if key in ("encoding",):
                    continue
                self.assertEqual(r["modules"][key]["level"], level, f"{name}.{key}")
            self.assertEqual(r["unknown"], [], name)

    def test_key_metrics(self):
        r = self.res["cdctest"]
        self.assertEqual(r["modules"]["mqtt"]["metrics"]["connack_return_codes"], {"4": 2})
        self.assertEqual(r["modules"]["mqtt"]["metrics"]["publish_success"], 0)
        self.assertEqual(r["modules"]["imu"]["metrics"]["dynamic_calibration_done_count"], 1)
        self.assertEqual(r["modules"]["tire"]["metrics"]["snapshots"], 57)
        self.assertEqual(r["modules"]["third_party"]["metrics"]["snapshots_of_10"], 14)
        channels = {c["channel"]: c["count"] for c in r["debug_channels"]}
        self.assertEqual(channels["File"], 8)
        self.assertEqual(channels["Monitor"], 521)
        self.assertEqual(channels["DynamicCalib/IMU raw"], 285)
        self.assertEqual(channels["Bracket logs"], 38)

        r = self.res["sleepcdc9"]
        self.assertEqual(r["modules"]["mqtt"]["metrics"]["publish_success"], 26)
        self.assertEqual(r["modules"]["gnss"]["metrics"]["fix_detail_lines"], 26)
        self.assertAlmostEqual(r["modules"]["gnss"]["metrics"]["fix_latest"]["lat"], 23.0253545)
        self.assertEqual(r["modules"]["bt"]["facts"]["bt_connected"], False)
        self.assertEqual(r["modules"]["bt"]["facts"]["conn_status"], 0x10)
        self.assertEqual(r["modules"]["bt"]["metrics"]["bt_auth_count"], 80)
        self.assertEqual(r["modules"]["bt"]["metrics"]["bt_reboot_count"], 2)
        self.assertEqual(r["modules"]["imu"]["metrics"]["dynamic_calibration_done_count"], 2)
        self.assertEqual(r["modules"]["third_party"]["metrics"]["snapshots_of_10"], 34)
        channels = {c["channel"]: c["count"] for c in r["debug_channels"]}
        self.assertEqual(channels["BT"], 84)
        self.assertEqual(channels["Bracket logs"], 90)
        self.assertEqual(channels["DynamicCalib/IMU raw"], 518)

        r = self.res["cdctest1"]
        self.assertEqual(r["modules"]["ecu"]["facts"]["ecu_mode"], 8)
        self.assertEqual(r["modules"]["mqtt"]["metrics"]["connack_return_codes"], {"4": 5})
        self.assertEqual(r["modules"]["imu"]["metrics"]["dynamic_calibration_done_count"], 1)
        self.assertEqual(r["modules"]["tire"]["metrics"]["snapshots"], 190)

        r = self.res["BT1208"]
        self.assertEqual(r["modules"]["gnss"]["metrics"]["fix_detail_lines"], 13)
        self.assertEqual(r["modules"]["bt"]["metrics"]["bt_reboot_count"], 1)
        self.assertEqual(r["modules"]["tire"]["metrics"]["snapshots"], 78)


if __name__ == "__main__":
    unittest.main(verbosity=2)
