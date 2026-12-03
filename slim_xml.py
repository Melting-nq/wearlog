"""Create a smaller XML specifically for the Wearlog dashboard."""
import argparse
from datetime import date
from pathlib import Path
from xml.etree.ElementTree import Element, tostring

from wearlog.ingest import TYPES, xml_records

FIELDS = ("type", "sourceName", "device", "unit", "value", "startDate", "endDate")


def slim_file(source, destination, since=None):
    kept = 0
    with source.open("rb") as src, destination.open("xb") as dst:
        try:
            dst.write(b'<?xml version="1.0" encoding="UTF-8"?>\n<HealthData>\n')
            for attrs in xml_records(src):
                if attrs.get("type") not in TYPES:
                    continue
                if since is not None:
                    # Keep intervals that cross the cutoff, including overnight sleep.
                    if attrs.get("endDate", "")[:10] < since.isoformat():
                        continue
                fields = {k: attrs[k] for k in FIELDS if k in attrs}
                dst.write(tostring(Element("Record", fields), encoding="utf-8"))
                dst.write(b"\n")
                kept += 1
            dst.write(b"</HealthData>\n")
            dst.flush()
        except BaseException:
            dst.close()
            destination.unlink()
            raise
    return kept


def main():
    parser = argparse.ArgumentParser(description="在本地精简 Apple 健康 XML，另存为同目录下的 .wearlog.xml。")
    parser.add_argument("xml", type=Path, help="原始 XML 文件路径")
    parser.add_argument("--since", type=date.fromisoformat, help="仅保留结束日期在此日及以后的记录，如 2025-01-01")
    parser.add_argument("--output", type=Path, help="输出路径，须为新文件")
    args = parser.parse_args()
    output = args.output or args.xml.with_suffix(".wearlog.xml")
    try:
        count = slim_file(args.xml, output, args.since)
    except FileExistsError:
        parser.exit(1, "输出文件已存在，请用 --output 指定新的文件名。\n")
    except (ValueError, OSError) as exc:
        parser.exit(1, f"精简失败：{exc}\n")
    print(f"已保留 {count:,} 条记录：{output}")
    print(f"原文件 {args.xml.stat().st_size / 2**20:.2f} MiB → 精简文件 {output.stat().st_size / 2**20:.2f} MiB")
    if count == 0:
        print("没有匹配记录，请检查日期范围或数据类型。")


if __name__ == "__main__":
    main()
