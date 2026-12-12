#include "community_store.h"
#include <cassert>
#include <filesystem>
#include <iostream>
#include <chrono>
using namespace btcn2_community;
int main(){
 const auto dir=std::filesystem::temp_directory_path()/("btcn2-store-test-"+std::to_string(std::chrono::steady_clock::now().time_since_epoch().count()));std::filesystem::create_directory(dir);
 const auto path=(dir/"messages.sqlite").string();constexpr int64_t now=2000000000;
 // Simulate another SQLite client (e.g. wallet) sharing process lifetime.
 SQLiteRuntime::Acquire(); sqlite3* other=nullptr;assert(sqlite3_open(":memory:",&other)==SQLITE_OK);
 std::vector<unsigned char> key(32,42);int64_t seq=0;
 {Store s;s.Open(path,"chain-A");assert(s.Identity().empty());s.SetIdentity(key.data(),key.size());assert(s.Identity()==key);
  seq=s.Insert({0,now,std::string(64,'a'),{1,2,3}},now);assert(seq>0);assert(s.Insert({0,now,std::string(64,'a'),{1,2,3}},now)==0);
  assert(s.Insert({0,now-2*86400,std::string(64,'b'),{4,5}},now)>seq);assert(s.Insert({0,now-31*86400,std::string(64,'c'),{6}},now)>0);
  auto r=s.Read(0,100,now-HISTORY_TTL);assert(r.size()==2&&r[0].id==std::string(64,'b'));assert(s.Read(r[0].seq,100,now-HISTORY_TTL).size()==1);assert(s.Read(0,100,now-86400).size()==1);
 }
 assert(sqlite3_exec(other,"CREATE TABLE wallet_probe(x)",nullptr,nullptr,nullptr)==SQLITE_OK);sqlite3_close(other);SQLiteRuntime::Release();
 {Store s;s.Open(path,"chain-A");assert(s.Identity()==key);assert(s.Read(0,100,now-HISTORY_TTL).size()==2);assert(s.Insert({0,now,std::string(64,'a'),{1}},now)==0);s.Prune(now+32*86400);assert(s.Read(0,100,0).empty());}
 bool mismatch=false;try{Store s;s.Open(path,"chain-B");}catch(const std::exception&){mismatch=true;}assert(mismatch);
 {Store s;s.Open(path,"chain-A");SQLiteRuntime::Acquire();sqlite3* wallet=nullptr;assert(sqlite3_open(":memory:",&wallet)==SQLITE_OK);sqlite3_close(wallet);SQLiteRuntime::Release();assert(s.Identity()==key);}
 std::filesystem::remove_all(dir);std::cout<<"PASS: SQLite restart, identity, dedup, history cursor, TTL, network isolation, shared SQLite lifetime\n";
}
