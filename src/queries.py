from pymongo import MongoClient
from config import config
from datetime import datetime, timedelta
import json

class CDCReporter:
    def __init__(self):
        self.client = MongoClient(config.MONGODB_URI)
        self.db = self.client[config.MONGODB_DB]
        self.collection = self.db['change_logs']
        self.stats_collection = self.db['statistics']
    
    def get_last_n_changes(self, n=10):
        """Rapor 1: Son N değişikliği getir"""
        print(f"\n{'='*70}")
        print(f"SON {n} DEĞİŞİKLİK")
        print(f"{'='*70}\n")
        
        changes = self.collection.find().sort("changed_at", -1).limit(n)
        
        for i, change in enumerate(changes, 1):
            print(f"{i}. {change['operation']} - {change['table']} (Record ID: {change['record_id']})")
            print(f"    Zaman: {change['changed_at']}")
            
            if change['operation'] == 'INSERT':
                print(f"    Yeni Veri: {json.dumps(change['new_data'], indent=6, ensure_ascii=False)}")
            elif change['operation'] == 'UPDATE':
                print(f"    Eski Veri: {json.dumps(change['old_data'], indent=6, ensure_ascii=False)}")
                print(f"    Yeni Veri: {json.dumps(change['new_data'], indent=6, ensure_ascii=False)}")
            elif change['operation'] == 'DELETE':
                print(f"    Silinen Veri: {json.dumps(change['old_data'], indent=6, ensure_ascii=False)}")
            
            print()
        
        return list(self.collection.find().sort("changed_at", -1).limit(n))
    
    def get_most_changed_customer(self):
        """Rapor 2: En çok değişiklik yapılan müşteri"""
        print(f"\n{'='*70}")
        print(f" EN ÇOK DEĞİŞİKLİK YAPILAN MÜŞTERİ")
        print(f"{'='*70}\n")
        
        # Aggregate to count changes per customer
        pipeline = [
            {
                "$match": {
                    "customer_id": {"$exists": True, "$ne": None}
                }
            },
            {
                "$group": {
                    "_id": "$customer_id",
                    "change_count": {"$sum": 1},
                    "customer_name": {"$first": "$name"},
                    "operations": {
                        "$push": {
                            "operation": "$operation",
                            "table": "$table",
                            "changed_at": "$changed_at"
                        }
                    }
                }
            },
            {
                "$sort": {"change_count": -1}
            },
            {
                "$limit": 5
            }
        ]
        
        results = list(self.collection.aggregate(pipeline))
        
        if not results:
            print("  Henüz müşteri ile ilgili değişiklik yok.\n")
            return []
        
        for i, result in enumerate(results, 1):
            print(f"{i}. Müşteri ID: {result['_id']}")
            if result.get('customer_name'):
                print(f"   İsim: {result['customer_name']}")
            print(f"    Toplam Değişiklik: {result['change_count']}")
            
            # Count operations by type
            ops_count = {}
            for op in result['operations']:
                ops_count[op['operation']] = ops_count.get(op['operation'], 0) + 1
            
            print(f"    Operasyonlar: {ops_count}")
            print()
        
        return results
    
    def get_most_changed_table(self):
        """Rapor 3: En çok güncellenen tablo"""
        print(f"\n{'='*70}")
        print(f" TABLO BAZINDA DEĞİŞİKLİK İSTATİSTİKLERİ")
        print(f"{'='*70}\n")
        
        pipeline = [
            {
                "$group": {
                    "_id": "$table",
                    "total_changes": {"$sum": 1},
                    "inserts": {
                        "$sum": {"$cond": [{"$eq": ["$operation", "INSERT"]}, 1, 0]}
                    },
                    "updates": {
                        "$sum": {"$cond": [{"$eq": ["$operation", "UPDATE"]}, 1, 0]}
                    },
                    "deletes": {
                        "$sum": {"$cond": [{"$eq": ["$operation", "DELETE"]}, 1, 0]}
                    }
                }
            },
            {
                "$sort": {"total_changes": -1}
            }
        ]
        
        results = list(self.collection.aggregate(pipeline))
        
        if not results:
            print("⚠️  Henüz değişiklik kaydı yok.\n")
            return []
        
        for i, result in enumerate(results, 1):
            print(f"{i}. Tablo: {result['_id']}")
            print(f"    Toplam Değişiklik: {result['total_changes']}")
            print(f"    INSERT: {result['inserts']}")
            print(f"    UPDATE: {result['updates']}")
            print(f"    DELETE: {result['deletes']}")
            print()
        
        # Determine most changed table
        if results:
            most_changed = results[0]
            print(f"En çok güncellenen tablo: {most_changed['_id']} ({most_changed['total_changes']} değişiklik)\n")
        
        return results
    
    def get_changes_by_operation(self):
        """Rapor 4: Operasyon tipine göre değişiklikler"""
        print(f"\n{'='*70}")
        print(f" OPERASYON TİPİNE GÖRE DEĞİŞİKLİKLER")
        print(f"{'='*70}\n")
        
        pipeline = [
            {
                "$group": {
                    "_id": "$operation",
                    "count": {"$sum": 1}
                }
            },
            {
                "$sort": {"count": -1}
            }
        ]
        
        results = list(self.collection.aggregate(pipeline))
        
        for result in results:
            print(f"   {result['_id']}: {result['count']}")
        
        print()
        return results
    
    def get_changes_in_time_range(self, hours=24):
        """Rapor 5: Son N saatteki değişiklikler"""
        print(f"\n{'='*70}")
        print(f" SON {hours} SAATTEKİ DEĞİŞİKLİKLER")
        print(f"{'='*70}\n")
        
        time_threshold = datetime.utcnow() - timedelta(hours=hours)
        
        changes = self.collection.find({
            "changed_at": {"$gte": time_threshold}
        }).sort("changed_at", -1)
        
        count = self.collection.count_documents({
            "changed_at": {"$gte": time_threshold}
        })
        
        print(f" Toplam Değişiklik: {count}\n")
        
        for i, change in enumerate(changes, 1):
            print(f"{i}. {change['operation']} - {change['table']} (ID: {change['record_id']}) @ {change['changed_at']}")
        
        print()
        return list(changes)
    
    def get_overall_statistics(self):
        """Genel İstatistikler"""
        print(f"\n{'='*70}")
        print(f" GENEL İSTATİSTİKLER")
        print(f"{'='*70}\n")
        
        # Total documents
        total = self.collection.count_documents({})
        print(f" Toplam Log Kaydı: {total}")
        
        # Get stats from statistics collection
        stats = self.stats_collection.find_one({"_id": "totals"})
        if stats:
            print(f"\n Operasyon İstatistikleri:")
            print(f"    Toplam INSERT: {stats.get('total_insert', 0)}")
            print(f"    Toplam UPDATE: {stats.get('total_update', 0)}")
            print(f"    Toplam DELETE: {stats.get('total_delete', 0)}")
            print(f"\n Tablo Bazında:")
            print(f"   Orders - INSERT: {stats.get('orders_insert', 0)}, UPDATE: {stats.get('orders_update', 0)}, DELETE: {stats.get('orders_delete', 0)}")
            print(f"   Customers - INSERT: {stats.get('customers_insert', 0)}, UPDATE: {stats.get('customers_update', 0)}, DELETE: {stats.get('customers_delete', 0)}")
            print(f"\n Son Güncelleme: {stats.get('last_updated', 'N/A')}")
        
        print()
        return stats
    
    def generate_full_report(self):
        """Tüm raporları çalıştır"""
        print("\n" + "="*70)
        print(" CDC PROJESİ - KAPSAMLI RAPOR")
        print("="*70)
        print(f" Rapor Tarihi: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print("="*70)
        
        # Run all reports
        self.get_overall_statistics()
        self.get_last_n_changes(10)
        self.get_most_changed_customer()
        self.get_most_changed_table()
        self.get_changes_by_operation()
        self.get_changes_in_time_range(24)
        
        print("="*70)
        print(" RAPOR TAMAMLANDI")
        print("="*70 + "\n")
    
    def close(self):
        """Close connection"""
        self.client.close()

def main():
    """Main entry point"""
    reporter = CDCReporter()
    reporter.generate_full_report()
    reporter.close()

if __name__ == "__main__":
    main()