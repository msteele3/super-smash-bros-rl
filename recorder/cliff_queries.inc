// The 1.0.0 ground-module caller leaves its two rectangle corners in its own stack frame.
// The stage query has already tested the line and ranked its candidates at the first site.
struct CliffCandidate {
    unsigned long line;
    unsigned x, y, direction, padding;
};
struct CliffQuery {
    unsigned long begins, passes, ends;
    unsigned fighter, flags;
    int mode, selector, direction;
    unsigned layer, bounds[4];
    CliffCandidate preferred, alternate, selected;
    unsigned caller_module, caller_site, gate_bits, padding;
};
static_assert(sizeof(CliffCandidate) == 24 && sizeof(CliffQuery) == 152);
struct CliffShortlist {
    const void* frame_key;
    const void* first;
    const void* second;
    CliffCandidate preferred, alternate;
};
CliffShortlist cliff_shortlists[32];
CliffQuery cliff_pending[128], cliff_published[128];
const void* cliff_gate_frames[128];
unsigned cliff_pending_count, cliff_header[2];
bool cliff_lock, cliff_enabled, cliff_loss;

inline __attribute__((always_inline)) void copy_cliff_candidate(volatile CliffCandidate& out,
                                                                const void* node) {
    const auto point = node ? at<void*>(node, 0x20) : nullptr;
    out.line = node ? at<unsigned long>(node, 0x28) : 0;
    out.x = point ? at<unsigned>(point, 0x10) : 0;
    out.y = point ? at<unsigned>(point, 0x14) : 0;
    out.direction = node ? at<unsigned>(node, 0x40) : 0;
}
void cliff_ranked(InlineState* ctx) {
    auto fp = reinterpret_cast<const char*>(ctx->gpr[29]);
    if (!__atomic_load_n(&cliff_enabled, __ATOMIC_ACQUIRE) ||
        at<unsigned long>(fp, 8) != image_base + 0x37d698)
        return;
    while (__atomic_test_and_set(&cliff_lock, __ATOMIC_ACQUIRE)) {
    }
    if (cliff_enabled) {
        CliffShortlist* note = nullptr;
        for (auto& item : cliff_shortlists)
            if (!item.frame_key) {
                note = &item;
                break;
            }
        if (note) {
            note->frame_key = fp;
            note->first = at<void*>(fp - 0xb8, 0);
            note->second = at<void*>(fp - 0xb0, 0);
            copy_cliff_candidate(note->preferred, note->first);
            copy_cliff_candidate(note->alternate, note->second);
        } else
            cliff_loss = true;
    }
    __atomic_clear(&cliff_lock, __ATOMIC_RELEASE);
}
void cliff_returned(InlineState* ctx) {
    const auto fp = reinterpret_cast<const char*>(ctx->gpr[29]);
    if (at<unsigned long>(fp, 8) != image_base + 0x37d698)
        return;
    if (!__atomic_load_n(&cliff_enabled, __ATOMIC_ACQUIRE))
        return;
    const auto ground = at<void*>(fp - 8, 0);
    const auto data = at<void*>(ground, 0x28);
    const auto caller = at<char*>(fp, 0);
    const auto site = at<unsigned long>(caller, 8) - 4;
    const auto common = __atomic_load_n(&common_base, __ATOMIC_ACQUIRE);
    const auto chosen = reinterpret_cast<void*>(ctx->gpr[21]);
    unsigned fighter = ~0u;
    const auto tables = *category_tables;
    if (tables && tables[0]) {
        const auto objects = at<char*>(tables[0], 8);
        const auto slots = at<unsigned>(tables[0], 0x18);
        if (objects && slots <= 4096)
            for (unsigned i = 0; i < slots; ++i) {
                auto obj = objects + i * object_strides[0];
                if (at<unsigned char>(obj, 0x3a) <= 3 || (at<unsigned>(obj, 8) >> 16) != i)
                    continue;
                auto acc = at<void*>(obj, 0x20);
                if (acc && at<void*>(acc, 0x58) == ground) {
                    fighter = at<unsigned>(obj, 8);
                    break;
                }
            }
    }
    while (__atomic_test_and_set(&cliff_lock, __ATOMIC_ACQUIRE)) {
    }
    CliffShortlist* note = nullptr;
    for (auto& item : cliff_shortlists)
        if (item.frame_key == fp) {
            note = &item;
            break;
        }
    if (chosen && !note)
        cliff_loss = true;
    if (cliff_enabled && cliff_pending_count < 128) {
        const auto slot = cliff_pending_count++;
        volatile auto& out = cliff_pending[slot];
        out.caller_module =
            common && site - common < 0x54f000 ? 2u : (site - image_base < 0x2ee2000 ? 1u : 0u);
        out.caller_site =
            out.caller_module == 2 ? site - common : (out.caller_module == 1 ? site - image_base : 0u);
        out.gate_bits = 0;
        cliff_gate_frames[slot] = chosen && out.caller_module == 2 && out.caller_site == 0x3a2c8
                                      ? at<void*>(caller, 0)
                                      : nullptr;
        out.begins = __atomic_load_n(&begin_count, __ATOMIC_RELAXED);
        out.passes = __atomic_load_n(&collision_count, __ATOMIC_RELAXED);
        out.ends = __atomic_load_n(&frame, __ATOMIC_RELAXED);
        out.fighter = fighter;
        out.mode = at<int>(ground, 0x40);
        out.selector = at<int>(data, 0x510);
        out.direction = at<int>(data, 0x50c);
        out.layer = at<unsigned>(data, 0x398);
        out.bounds[0] = at<unsigned>(caller - 0x30, 0);
        out.bounds[1] = at<unsigned>(caller - 0x30, 4);
        out.bounds[2] = at<unsigned>(caller - 0x20, 0);
        out.bounds[3] = at<unsigned>(caller - 0x20, 4);
        out.flags = (note ? 1u : 0u) | (note && note->first ? 2u : 0u) |
                    (note && note->second ? 4u : 0u) | (chosen ? 8u : 0u) |
                    (chosen && note && chosen == note->first ? 16u : 0u) |
                    (chosen && note && chosen == note->second ? 32u : 0u);
        // Store only the candidate data indicated by the flags. Unused slots may be recycled.
        if (note) {
            out.preferred.line = note->preferred.line;
            out.preferred.x = note->preferred.x;
            out.preferred.y = note->preferred.y;
            out.preferred.direction = note->preferred.direction;
            out.alternate.line = note->alternate.line;
            out.alternate.x = note->alternate.x;
            out.alternate.y = note->alternate.y;
            out.alternate.direction = note->alternate.direction;
        }
        copy_cliff_candidate(out.selected, chosen);
    } else if (cliff_enabled)
        cliff_loss = true;
    if (note)
        note->frame_key = nullptr;
    __atomic_clear(&cliff_lock, __ATOMIC_RELEASE);
}
inline __attribute__((always_inline)) void record_cliff_gate(InlineState* ctx, unsigned shift) {
    // The normal common routine issues one stage search, then short-circuits at the first failed check.
    // Its stack frame links these checks to that exact call even when the fighter runs the routine twice per update.
    // If a sample has already drained the call, later checks stay unknown in that immutable sample.
    if (!__atomic_load_n(&cliff_enabled, __ATOMIC_ACQUIRE))
        return;
    const auto fp = reinterpret_cast<void*>(ctx->gpr[29]);
    const bool pass = ctx->gpr[0] & 1;
    while (__atomic_test_and_set(&cliff_lock, __ATOMIC_ACQUIRE)) {
    }
    for (unsigned n = cliff_pending_count; n > 0; --n)
        if (cliff_gate_frames[n - 1] == fp) {
            cliff_pending[n - 1].gate_bits |= (pass ? 3u : 1u) << shift;
            if (!pass || shift == 6)
                cliff_gate_frames[n - 1] = nullptr;
            break;
        }
    __atomic_clear(&cliff_lock, __ATOMIC_RELEASE);
}
void cliff_stick_checked(InlineState* ctx) {
    record_cliff_gate(ctx, 0);
}
void cliff_term_checked(InlineState* ctx) {
    record_cliff_gate(ctx, 2);
}
void cliff_status_checked(InlineState* ctx) {
    record_cliff_gate(ctx, 4);
}
void cliff_timer_checked(InlineState* ctx) {
    record_cliff_gate(ctx, 6);
}
void install_cliff_gates(unsigned long base) {
    A64InlineHook(reinterpret_cast<void*>(base + 0x3a360), reinterpret_cast<void*>(cliff_stick_checked));
    A64InlineHook(reinterpret_cast<void*>(base + 0x3a3a8), reinterpret_cast<void*>(cliff_term_checked));
    A64InlineHook(reinterpret_cast<void*>(base + 0x3a3d4),
                  reinterpret_cast<void*>(cliff_status_checked));
    A64InlineHook(reinterpret_cast<void*>(base + 0x3a42c), reinterpret_cast<void*>(cliff_timer_checked));
}
void drain_cliff_queries(bool ready) {
    while (__atomic_test_and_set(&cliff_lock, __ATOMIC_ACQUIRE)) {
    }
    cliff_header[0] = cliff_pending_count;
    cliff_header[1] = unsigned(cliff_enabled) | (cliff_loss ? 2u : 0u);
    for (unsigned i = 0; i < cliff_pending_count; ++i)
        cliff_published[i] = cliff_pending[i];
    if (!ready)
        for (auto& item : cliff_shortlists)
            item.frame_key = nullptr;
    cliff_pending_count = 0;
    cliff_loss = false;
    __atomic_store_n(&cliff_enabled, ready, __ATOMIC_RELEASE);
    __atomic_clear(&cliff_lock, __ATOMIC_RELEASE);
}
