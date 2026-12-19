#pragma once
#include "network.hpp"
#include <cassert>
#include <algorithm>
#include <vector>
#include <iostream>

// One network, one class, one flit per packet. Passive counters only.
namespace Probe {
constexpr int start=3000, stop=6000;
struct Input {
    long long sum=0, departures=0, residence=0, behind=0, delayed=0;
    int peak=0, longest=0, last[16]={};
};
struct Endpoint {
    long long packets=0, source=0, network=0, injected=0, sentTo=0;
};
inline Input port[64][16];
inline Endpoint ep[64];
inline std::vector<int> stamp;
inline std::vector<int> base;

inline void enter(int t, int id) {
    if(t>=stop) return;
    if(int(stamp.size())<=id) stamp.resize(id+1,-1);
    assert(stamp[id]==-1);
    stamp[id]=t;
}
inline void leave(int t,int id,int r,int i,int vc) {
    if(t>=stop) return;
    int a=stamp.at(id);
    assert(a>=0 && t>a && r>=0 && r<64 && i>=0 && i<16 && vc>=0 && vc<16);
    stamp[id]=-1;
    Input &x=port[r][i];
    if(t>=start) {
        ++x.departures;
        x.residence+=t-a;
        // Time until previous flit in this VC leaves. Remaining excess
        // over the one-cycle minimum includes arbitration/credit stalls.
        int blocked=std::max(0,x.last[vc]-a);
        assert(blocked<=t-a-1);
        x.behind+=blocked;
        x.delayed+=(t-a>1);
        x.longest=std::max(x.longest,t-a);
    }
    x.last[vc]=t;
}
inline void sent(int t, const Flit *f) {
    if(t<start || t>=stop) return;
    ++ep[f->src].injected;
    ++ep[f->dest].sentTo;
}
inline void receive(int t,int dest,const Flit *f) {
    if(t<start || t>=stop) return;
    assert(f->head && f->tail && dest==f->dest && f->ctime<=f->itime && f->itime<=t);
    Endpoint &x=ep[dest];
    ++x.packets;
    x.source+=f->itime-f->ctime;
    x.network+=t-f->itime;
}
inline void sample(int t,Network *net) {
    if(t<start-1 || t>=stop) return;
    const auto &channels=net->GetChannels();
    if(t==start-1) {
        for(auto c:channels) base.push_back(c->GetActivity().at(0));
        return;
    }
    for(auto r:net->GetRouters()) {
        for(int i=0;i<r->NumInputs();++i) {
            Input &x=port[r->GetID()][i];
            int n=r->GetBufferOccupancy(i);
            assert(n>=0 && n<=256);
            x.sum+=n;
            x.peak=std::max(x.peak,n);
        }
    }
    if(t!=stop-1) return;
    std::cout<<"PROBE "<<start<<" "<<stop<<"\n";
    for(unsigned j=0;j<channels.size();++j) {
        auto c=channels[j];
        std::cout<<"LINK "<<j<<" "<<c->GetSource()->GetID()<<" "<<c->GetSourcePort()
                 <<" "<<c->GetSink()->GetID()<<" "<<c->GetSinkPort()
                 <<" "<<c->GetActivity().at(0)-base.at(j)<<"\n";
    }
    for(auto r:net->GetRouters()) for(int i=0;i<r->NumInputs();++i) {
        auto &x=port[r->GetID()][i];
        std::cout<<"INPUT "<<r->GetID()<<" "<<i<<" "<<x.sum<<" "<<x.peak
                 <<" "<<x.departures<<" "<<x.residence<<" "<<x.behind
                 <<" "<<x.delayed<<" "<<x.longest<<"\n";
    }
    for(int d=0;d<64;++d) {
        auto &x=ep[d];
        std::cout<<"ENDPT "<<d<<" "<<net->GetEject(d)->GetSource()->GetID()
                 <<" "<<x.injected<<" "<<x.sentTo<<" "<<x.packets<<" "<<x.source<<" "<<x.network<<"\n";
    }
}
}
