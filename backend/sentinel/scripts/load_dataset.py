"""
SentinelAI CLI Script — Dataset Loader & Benchmark Evaluator.

Usage:
    # List all available batches
    python -m sentinel.scripts.load_dataset --list-batches

    # Import first 10 cases of Batch 1 and run intelligence pipeline
    python -m sentinel.scripts.load_dataset --batch 1 --limit 10

    # Import entire Batch 1 (50 pilot cases)
    python -m sentinel.scripts.load_dataset --batch 1

    # Run benchmark evaluation against ground truth on Batch 1 (first 20 cases)
    python -m sentinel.scripts.load_dataset --evaluate --batch 1 --limit 20
"""

import argparse
import asyncio
import json
import logging
import sys

import sentinel.database
from sentinel.services.dataset_loader import (
    evaluate_dataset_batch,
    get_available_batches,
    import_batch_cases,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("sentinel.scripts.load_dataset")


async def main():
    parser = argparse.ArgumentParser(description="SentinelAI Synthetic Dataset Loader & Evaluator")
    parser.add_argument("--batch", type=int, default=1, help="Batch number to import (1-12, default: 1)")
    parser.add_argument("--limit", type=int, default=None, help="Maximum number of cases to import/evaluate")
    parser.add_argument("--offset", type=int, default=0, help="Offset into batch cases")
    parser.add_argument("--no-pipeline", action="store_true", help="Skip running the intelligence analysis pipeline")
    parser.add_argument("--evaluate", action="store_true", help="Run benchmark evaluation against ground truth")
    parser.add_argument("--list-batches", action="store_true", help="List all available batches and exit")
    args = parser.parse_args()

    if args.list_batches:
        batches = get_available_batches()
        print(f"\nFound {len(batches)} synthetic dataset batches:")
        print(f"{'Batch':<25} | {'Cases':<8} | {'Validation Status'}")
        print("-" * 55)
        for b in batches:
            v_status = b.get("metadata", {}).get("validation_status", "unknown")
            print(f"{b['batch_name']:<25} | {b['case_count']:<8} | {v_status}")
        print()
        return

    await sentinel.database.init_db()

    async with sentinel.database.async_session_factory() as db:
        if args.evaluate:
            limit = args.limit or 20
            logger.info(f"Evaluating Batch {args.batch} against ground truth (sample size: {limit})...")
            results = await evaluate_dataset_batch(db, batch_num=args.batch, limit=limit)
            print("\n" + "=" * 60)
            print(f"SENTINELAI EVALUATION REPORT — BATCH {args.batch}")
            print("=" * 60)
            print(f"Sample Size:            {results['sample_size']} cases")
            print(f"Typology Accuracy:      {results['typology_accuracy'] * 100:.1f}%")
            print(f"Core Signal Recall:     {results['core_signal_recall'] * 100:.1f}%")
            print("-" * 60)
            print("Sample Predictions:")
            for r in results["detailed_results"][:5]:
                match_str = "MATCH" if r["typology_match"] else "MISMATCH"
                print(
                    f"[{r['case_id']}] GT: {r['ground_truth_typology']:<20} | "
                    f"Pred: {r['detected_typology']:<20} | {match_str} | "
                    f"Score: {r['risk_score']}/100 ({r['priority_tier']})"
                )
            print("=" * 60 + "\n")
        else:
            run_pipeline = not args.no_pipeline
            logger.info(f"Importing Batch {args.batch} (limit={args.limit}, pipeline={run_pipeline})...")
            summary = await import_batch_cases(
                db=db,
                batch_num=args.batch,
                limit=args.limit,
                offset=args.offset,
                run_pipeline=run_pipeline,
            )
            print("\n" + "=" * 60)
            print(f"IMPORT COMPLETE — BATCH {args.batch}")
            print("=" * 60)
            print(f"Total Cases Imported:        {summary['total_imported']}")
            print(f"Pipeline Executed:           {summary['pipeline_executed']}")
            print(f"Time Taken:                  {summary['elapsed_seconds']}s")
            print(f"Unique Clusters Identified:  {summary['unique_clusters_identified']}")
            print("Detected Typologies Distribution:")
            for typo, count in summary["detected_typologies"].items():
                print(f"  - {typo}: {count}")
            print("=" * 60 + "\n")


if __name__ == "__main__":
    asyncio.run(main())
