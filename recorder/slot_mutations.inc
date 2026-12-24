// The regular slot bank is shared by the standard set/commit and clear paths on build fd471eb4.
struct SlotMutation {
    unsigned long sequence, begins, collisions, ends, bone, attribute, motion;
    unsigned owner, kind;
    int entry, status, slot, group;
    unsigned operation, before, after, shape, angle, context;
    float animation, power, radius;
    Vec local_a, local_b;
    unsigned reserved;
};
static_assert(sizeof(SlotMutation) == 144);
using SlotMethod = unsigned long (*)(void*, int, int);
SlotMethod original_commit_slot, original_clear_slot;
SlotMutation pending_slots[256], published_slots[256];
unsigned pending_slot_count;
unsigned long slot_sequence;
unsigned slot_epoch;
bool slot_lock, slot_overflow;

const char* slot_entry(void* module, int slot) {
    if (slot < 0 || at<unsigned long>(module, 0) != image_base + 0x405b3d0)
        return nullptr;
    auto count = at<unsigned long>(module, 0x60);
    auto entries = at<const char*>(module, 0x68);
    return entries && static_cast<unsigned>(slot) < count
               ? entries + static_cast<unsigned long>(slot) * 0x120
               : nullptr;
}
unsigned long record_slot(SlotMethod original, unsigned operation, void* module, int slot,
                          int argument) {
    const auto epoch = __atomic_load_n(&slot_epoch, __ATOMIC_ACQUIRE);
    if (!(epoch & 1u))
        return original(module, slot, argument);
    auto data = slot_entry(module, slot);
    if (!data || (operation == 2 && !at<unsigned>(data, 0xf8)))
        return original(module, slot, argument);
    SlotMutation e{};
    e.begins = __atomic_load_n(&begin_count, __ATOMIC_RELAXED);
    e.collisions = __atomic_load_n(&collision_count, __ATOMIC_RELAXED);
    e.ends = __atomic_load_n(&frame, __ATOMIC_RELAXED);
    e.operation = operation;
    e.slot = slot;
    e.before = at<unsigned>(data, 0xf8);
    e.group = operation == 1 ? argument : at<int>(data, 0x100);
    e.bone = at<unsigned long>(data, 0x48) & 0xffffffffffUL;
    e.attribute = at<unsigned long>(data, 0x58) & 0xffffffffffUL;
    e.local_a = at<Vec>(data, 0);
    e.local_b = at<Vec>(data, 0x10);
    e.power = at<float>(data, 0x20);
    e.radius = at<float>(data, 0x24);
    e.angle = at<unsigned>(data, 0x28);
    e.shape = at<unsigned char>(data, 0x73);
    e.owner = ~0u;
    e.kind = ~0u;
    e.entry = -1;
    e.status = -1;
    if (auto a = at<void*>(module, 8)) {
        e.owner = at<unsigned>(a, 8);
        auto obj = current_object(e.owner);
        if (obj && at<void*>(obj, 0x20) == a && at<void*>(a, 0xa0) == module) {
            e.context |= 1;
            e.kind = at<unsigned>(obj, 12);
            unsigned owner = e.owner;
            if (e.owner >> 28) {
                auto team = at<void*>(a, 0xd8);
                owner = team ? query<unsigned>(team, 0xa8) : ~0u;
            }
            if ((owner >> 28) == 0 && current_object(owner))
                e.entry = entry_id(owner);
            if (auto s = at<void*>(a, 0x40)) {
                e.status = query<int>(s, 0x110);
                e.context |= 2;
            }
            if (auto m = at<void*>(a, 0x88)) {
                e.motion = query<unsigned long>(m, 0x120) & 0xffffffffffUL;
                e.animation = query<float>(m, 0x140);
                e.context |= 4;
            }
        }
    }
    const auto result = original(module, slot, argument);
    if (auto after = slot_entry(module, slot)) {
        e.after = at<unsigned>(after, 0xf8);
        e.context |= 8;
    }
    while (__atomic_test_and_set(&slot_lock, __ATOMIC_ACQUIRE)) {
    }
    if (epoch == __atomic_load_n(&slot_epoch, __ATOMIC_RELAXED)) {
        e.sequence = ++slot_sequence;
        if (pending_slot_count < 256)
            pending_slots[pending_slot_count++] = e;
        else
            slot_overflow = true;
    }
    __atomic_clear(&slot_lock, __ATOMIC_RELEASE);
    return result;
}
unsigned long commit_slot(void* m, int slot, int group) {
    return record_slot(original_commit_slot, 1, m, slot, group);
}
unsigned long clear_slot(void* m, int slot, int option) {
    return record_slot(original_clear_slot, 2, m, slot, option);
}
