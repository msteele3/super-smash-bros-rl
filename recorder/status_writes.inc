// Sample two points immediately after the fighter routine writes StatusModule.current.
// Skyline saves integer registers at inline sites. Copy floats as raw words here.
struct StatusWrite {
    unsigned long sequence, begins, collisions, ends, active;
    unsigned id, kind;
    int entry, before, after;
    unsigned site, flags, pos[3], facing, padding;
    unsigned long motion;
    unsigned animation, reserved;
};
struct WriteBox {
    unsigned long sequence, bone;
    unsigned slot, shape, angle, group, power, radius, local_a[3], local_b[3];
    unsigned primitive, world_a[3], world_delta[3], stored_radius;
};
static_assert(sizeof(StatusWrite) == 104 && sizeof(WriteBox) == 96);
StatusWrite pending_writes[128], published_writes[128];
WriteBox pending_write_boxes[256], published_write_boxes[256];
unsigned write_count, write_box_count, write_epoch;
unsigned long write_sequence;
bool write_lock, write_overflow, write_box_overflow;

[[gnu::always_inline]] inline void record_status(InlineState* ctx, unsigned site) {
    const auto epoch = __atomic_load_n(&write_epoch, __ATOMIC_ACQUIRE);
    if (!(epoch & 1))
        return;
    auto module = reinterpret_cast<void*>(ctx->gpr[19]);
    if (at<unsigned long>(module, 0) != image_base + 0x406d9f8)
        return;
    auto a = at<void*>(module, 8);
    if (!a || at<void*>(a, 0x40) != module || !*category_tables)
        return;
    unsigned id = at<unsigned>(a, 8);
    auto table = (*category_tables)[0];
    if (id >> 28 || !table || (id >> 16) >= at<unsigned>(table, 0x18))
        return;
    auto data = at<char*>(table, 8);
    if (!data)
        return;
    auto body = data + (id >> 16) * object_strides[0];
    if (at<unsigned>(body, 8) != id || at<void*>(body, 0x20) != a)
        return;
    while (__atomic_test_and_set(&write_lock, __ATOMIC_ACQUIRE)) {
    }
    if (epoch == __atomic_load_n(&write_epoch, __ATOMIC_RELAXED)) {
        if (write_count == 128)
            write_overflow = true;
        else {
            volatile StatusWrite& e = pending_writes[write_count++];
            const auto seq = ++write_sequence;
            e.sequence = seq;
            e.begins = __atomic_load_n(&begin_count, __ATOMIC_RELAXED);
            e.collisions = __atomic_load_n(&collision_count, __ATOMIC_RELAXED);
            e.ends = __atomic_load_n(&frame, __ATOMIC_RELAXED);
            e.id = id;
            e.kind = at<unsigned>(body, 12);
            e.entry = at<int>(body, 16);
            e.before = static_cast<int>(ctx->gpr[site == 2 ? 20 : 22]);
            e.after = site == 3 ? static_cast<int>(ctx->gpr[20]) : at<int>(module, 0x98);
            e.site = site;
            e.padding = 0;
            unsigned flags = 0;
            e.reserved = 0;
            e.motion = 0;
            e.animation = 0;
            auto motion = at<void*>(a, 0x88);
            if (motion && at<unsigned long>(motion, 0) == image_base + 0x406ce50) {
                e.motion = at<unsigned long>(motion, 0x68) & 0xffffffffffUL;
                e.animation = at<unsigned>(motion, 0x70);
                flags |= 16;
            }
            auto posture = at<void*>(a, 0x38);
            if (posture && at<unsigned long>(posture, 0) == image_base + 0x4061770) {
                for (unsigned j = 0; j < 3; ++j)
                    e.pos[j] = at<unsigned>(posture, 0x30 + 4 * j);
                e.facing = at<unsigned>(posture, 0xa8);
                flags |= 1;
            }
            auto attack = at<void*>(a, 0xa0);
            unsigned long active_mask = 0;
            if (attack && at<unsigned long>(attack, 0) == image_base + 0x405b3d0) {
                auto count = at<unsigned long>(attack, 0x60);
                auto bank = at<const char*>(attack, 0x68);
                if (count <= 64 && (!count || bank)) {
                    flags |= 2;
                    flags |= 4u | (at<unsigned char>(attack, 0x238) ? 8u : 0u);
                    for (unsigned i = 0; i < count; ++i) {
                        auto d = bank + i * 0x120;
                        if (!at<unsigned>(d, 0xf8))
                            continue;
                        active_mask |= 1UL << i;
                        if (write_box_count == 256) {
                            write_box_overflow = true;
                            continue;
                        }
                        volatile WriteBox& b = pending_write_boxes[write_box_count++];
                        b.sequence = seq;
                        b.slot = i;
                        b.shape = at<unsigned char>(d, 0x73);
                        b.angle = at<unsigned>(d, 0x28);
                        b.group = at<unsigned>(d, 0x100);
                        b.bone = at<unsigned long>(d, 0x48) & 0xffffffffffUL;
                        b.power = at<unsigned>(d, 0x20);
                        b.radius = at<unsigned>(d, 0x24);
                        for (unsigned j = 0; j < 3; ++j) {
                            b.local_a[j] = at<unsigned>(d, 4 * j);
                            b.local_b[j] = at<unsigned>(d, 0x10 + 4 * j);
                        }
                        b.primitive = 0;
                        auto groups = at<char*>(attack, 0x28);
                        if (b.group == 0 && i < 8 && groups) {
                            auto shape = at<void*>(groups, 0x30 + 8 * i);
                            auto vt = shape ? at<unsigned long>(shape, 0) : 0;
                            if (vt == image_base + 0x40642b8 || vt == image_base + 0x40642f0) {
                                unsigned offset = vt == image_base + 0x40642b8 ? 0x90 : 0x10;
                                b.primitive = offset == 0x90 ? 1 : 2;
                                for (unsigned j = 0; j < 3; ++j) {
                                    b.world_a[j] = at<unsigned>(shape, offset + 4 * j);
                                    b.world_delta[j] = at<unsigned>(shape, 0xb0 + 4 * j);
                                }
                                b.stored_radius = at<unsigned>(shape, 0xa0);
                            }
                        }
                    }
                }
            }
            e.flags = flags;
            e.active = active_mask;
        }
    }
    __atomic_clear(&write_lock, __ATOMIC_RELEASE);
}
void status_primary_write(InlineState* ctx) {
    record_status(ctx, 1);
}
void status_redirect_write(InlineState* ctx) {
    record_status(ctx, 2);
}
void status_exit_sample(InlineState* ctx) {
    record_status(ctx, 3);
}

void drain_status_writes(bool ready) {
    while (__atomic_test_and_set(&write_lock, __ATOMIC_ACQUIRE)) {
    }
    const unsigned epoch = __atomic_load_n(&write_epoch, __ATOMIC_RELAXED);
    header.write_flags = (epoch & 1) | (write_overflow ? 2 : 0) | (write_box_overflow ? 4 : 0);
    header.writes = write_count;
    header.write_boxes = write_box_count;
    for (unsigned i = 0; i < write_count; ++i)
        published_writes[i] = pending_writes[i];
    for (unsigned i = 0; i < write_box_count; ++i)
        published_write_boxes[i] = pending_write_boxes[i];
    write_count = write_box_count = 0;
    write_overflow = write_box_overflow = false;
    if (bool(epoch & 1) != ready)
        __atomic_store_n(&write_epoch, epoch + 1, __ATOMIC_RELEASE);
    __atomic_clear(&write_lock, __ATOMIC_RELEASE);
}
