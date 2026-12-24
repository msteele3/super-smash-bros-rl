// Read-only observations of Smash Ultimate 1.0.0 after the fighter-end and
// collision tasks. Each task has a separately enabled journal.
namespace nn::fs {
struct FileHandle {
    void* handle;
};
struct WriteOption {
    int flags;
};
enum DirectoryEntryType { Directory, File };
unsigned CreateFile(const char*, long);
unsigned CreateDirectory(const char*);
unsigned OpenFile(FileHandle*, const char*, int);
unsigned GetFileSize(long*, FileHandle);
unsigned SetFileSize(FileHandle, long);
unsigned WriteFile(FileHandle, long, const void*, unsigned long, const WriteOption&);
void CloseFile(FileHandle);
unsigned GetEntryType(DirectoryEntryType*, const char*);
} // namespace nn::fs
namespace nn::ro {
unsigned LookupSymbol(unsigned long*, const char*);
}
extern "C" void A64HookFunction(void*, void*, void**);
extern "C" void A64InlineHook(void*, void*);
extern "C" unsigned remaining() asm("_ZN3app14sv_information27get_remaining_time_as_frameEv");
extern "C" bool ready_go() asm("_ZN3app14sv_information11is_ready_goEv");
extern "C" bool active(unsigned) asm("_ZN3app16sv_battle_object9is_activeEj");
extern "C" void* accessor(unsigned) asm("_ZN3app16sv_battle_object15module_accessorEj");
extern "C" unsigned founder(unsigned) asm("_ZN3app16sv_battle_object14get_founder_idEj");
extern "C" void*
information(void*, int) asm("_ZNK3app14FighterManager23get_fighter_informationENS_14FighterEntryIDE");
extern "C" int dead_count(void*, int) asm("_ZNK3app18FighterInformation10dead_countEi");
extern "C" int suicide_count(void*, int) asm("_ZNK3app18FighterInformation13suicide_countEi");
extern "C" int beat_count(void*, int) asm("_ZNK3app18FighterInformation16total_beat_countEi");
extern "C" int
beat_difference(void*,
                int) asm("_ZNK3app14FighterManager28get_beat_point_diff_from_topENS_14FighterEntryIDE");
extern "C" int entry_id(unsigned) asm("_ZN3app7fighter20get_fighter_entry_idEj");
extern "C" int final_actor(void*) asm("_ZNK3app14FighterManager24get_final_actor_entry_idEv");
extern "C" bool manager_final(void*) asm("_ZNK3app14FighterManager8is_finalEv");
extern "C" void*
fighter_entry(void*, int) asm("_ZNK3app14FighterManager17get_fighter_entryENS_14FighterEntryIDE");
extern "C" unsigned current_fighter(void*) asm("_ZNK3app12FighterEntry18current_fighter_idEv");
using Simd4 = float __attribute__((vector_size(16)));
extern "C" int stage_id() asm("_ZN3app5stage12get_stage_idEv");
extern "C" Simd4 blast_zone() asm("_ZN3app6camera13get_dead_areaEv");
extern "C" Simd4 view_range() asm("_ZN3app6camera16get_camera_rangeEv");
extern "C" int kirby_copy_kind(const void*) asm(
    "_ZN3app24FighterSpecializer_Kirby13get_copy_kindERKNS_21FighterModuleAccessorE");
extern "C" bool luma_is_weak(void*) asm(
    "_ZN3app29WeaponSpecializer_RosettaTico7is_weakERNS_26BattleObjectModuleAccessorE");
extern "C" int ink_work_id(unsigned) asm("_ZN3app26FighterSpecializer_Inkling15get_ink_work_idEj");
extern "C" float ink_max(void*) asm("_ZN3app26FighterSpecializer_Inkling11get_ink_maxERNS_7FighterE");
extern "C" float
ink_shot_cost(void*) asm("_ZN3app26FighterSpecializer_Inkling21get_sub_ink_special_nERNS_7FighterE");
extern "C" float
ink_bomb_cost(void*) asm("_ZN3app26FighterSpecializer_Inkling22get_sub_ink_special_lwERNS_7FighterE");
extern "C" Simd4
screen_point(const Simd4&, bool) asm("_ZN3app17sv_camera_manager15world_to_screenERKN3phx8Vector3fEb");
extern "C" unsigned long tick() asm("_ZN2nn2os13GetSystemTickEv");
struct Vec {
    float x, y, z;
};
using PartnerVector = float __attribute__((vector_size(16)));
extern "C" PartnerVector ice_partner_position(void*) asm(
    "_ZN3app23FighterSpecializer_Popo20get_partner_positionERNS_26BattleObjectModuleAccessorE");
extern "C" unsigned long
ice_partner_motion(void*) asm("_ZN3app23FighterSpecializer_Popo23get_partner_motion_kindERNS_7FighterE");
struct XY {
    float x, y;
};
extern "C" void joint(unsigned, unsigned long, const Simd4&, Simd4&) asm(
    "_ZN3app16sv_battle_object33joint_global_position_with_offsetEjN3phx6Hash40ERKNS1_8Vector3fERS3_");

namespace {
template <class T> T at(const void* p, unsigned n) {
    return *reinterpret_cast<const T*>(static_cast<const char*>(p) + n);
}
template <class R, class... Args> R query(void* module, unsigned slot, Args... args) {
    auto method = at<R (*)(void*, Args...)>(at<void*>(module, 0), slot);
    return method(module, args...);
}
struct Header {
    unsigned magic, version, bytes, flags;
    unsigned long session, frame;
    unsigned timer, objects, boxes, lines;
    float blast[4], view[4];
    int stage;
    unsigned hurt_points;
    unsigned volumes, notifications;
    unsigned long object_begins, collision_passes;
    unsigned slow_phase;
    float slow_rate;
    unsigned long fighter_ends;
    unsigned sample_phase, reserved;
    unsigned pairs, pairs_enabled;
    unsigned queries, queries_enabled;
    unsigned joint_count, joint_flags;
    unsigned mutation_count, mutation_flags;
    unsigned writes, write_boxes, write_flags, write_reserved;
    unsigned filter_count, filter_flags;
};
struct JointQuery {
    unsigned owner, finite;
    unsigned long bone;
    Vec world;
    unsigned reserved;
};
struct ShapeInput {
    unsigned long token;
    int kind;
    unsigned radius_callback;
    Vec position, origin, delta, scale;
    float radius;
    Vec basis[3];
    unsigned normalize_basis, padding;
    unsigned filter_self, filter_target;
};
static_assert(sizeof(ShapeInput) == 120);
struct Interaction {
    unsigned flags, captured, parent, source, owner, log_flags;
    float amount, reaction, reaction_frames, angle;
    int hitstop, attack_team;
    unsigned long attribute;
    Vec hit_position;
    float facing;
    XY launch_speed, attack_speed;
};
struct TerrainTouch {
    unsigned long line;
    XY point, normal;
    int material;
    unsigned has_point;
};
struct StaleMove {
    unsigned serial;
    int kind;
    unsigned shield;
};
struct AttackPattern {
    unsigned flags, mode, count, serial;
    int kind;
    float multiplier;
    StaleMove moves[9];
    unsigned bank;
    float weights[10], shield_weight;
    unsigned padding;
};
struct AbsoluteDefinition {
    unsigned flags;
    int group;
    long selector;
    unsigned long attribute;
    float power;
    int angle, growth, fixed, base;
    unsigned reserved;
};
static_assert(sizeof(AbsoluteDefinition) == 48);
struct ChargeBlendCall {
    unsigned flags;
    int low, high;
    float ratio;
    unsigned long update, completed_passes, completed_ends;
};
struct AttackFlagCall {
    unsigned work_id, site, returned, count;
    unsigned long update, completed_passes, completed_ends;
};
struct AerialChoice {
    int kind;
    unsigned count;
    unsigned long update, completed_passes, completed_ends;
};
struct CommandRead {
    unsigned long begins, passes, ends;
    unsigned held, previous, triggered, released, x, y, reverse, mode;
};
struct CommandReadHistory {
    unsigned valid, total;
    CommandRead events[4];
};
struct Object {
    unsigned id, kind, category, founder;
    int entry, stocks, status, situation;
    unsigned long motion;
    Vec pos;
    float facing, damage, motion_frame, motion_rate, stick_x, stick_y;
    unsigned stopped;
    float speed_x, speed_y, shield, shield_max;
    int jumps_used, jumps_max, whole_hit_status;
    unsigned buttons;
    unsigned contact, ground_state, infliction, infliction_status;
    float collision_diamond[4][2];
    unsigned team_owner;
    int team, hit_team;
    unsigned team_valid;
    Interaction interaction;
    Vec hang_anchor;
    float hang_direction;
    unsigned timing_flags;
    int hit_stop_real_frame, item_stop, other_stop;
    float damage_reaction_frame, damage_reaction_frame_last;
    unsigned term_count, term_disagreements;
    unsigned char term_flags[256];
    float native_previous_frame;
    int motion_end_frame;
    unsigned playback_flags, reserved_playback;
    unsigned terrain_flags, terrain_mask, terrain_moment_mask, terrain_ground_mask;
    TerrainTouch touches[8];
    unsigned charge_flags;
    int charge_count, charge_capacity_int;
    float charge_capacity_float, shot_charge;
    int punch_power_add;
    unsigned boundary_flags;
    int loupe_frame, dead_reason, reserve_dead_area, loupe_interval;
    float loupe_damage, loupe_limit;
    unsigned magnifier_applications;
    unsigned hurt_group_flags;
    int total_hit_status, global_hit_status, xlu_frames, invincible_frames, reserved_hurt;
    unsigned score_flags;
    int rule_type, deaths, self_destructs, total_beats, beat_difference, beat_columns[8], beat_extra[3],
        reserved_score;
    unsigned control_valid, held, previous_held, triggered, released, pad_flags, commands[4];
    XY previous_stick, sub_stick, previous_sub_stick;
    unsigned item_flags, hand_item, hand_kind, reserved_item;
    unsigned kinetic_valid;
    int kinetic_type;
    XY kinetic_sums[5];
    unsigned pocket_work_count;
    int pocket_work[21]; // Pocket instance integer slots 0xb5..0xc9 on this build.
    unsigned identity_flags, entry_current;
    int work_entry, attack_air_landing_bits;
    unsigned guard_stiff_valid;
    int guard_stiff_frames;
    unsigned cliff_work_flags;
    int cliff_no_catch_frames, cliff_count, cliff_wait_frames;
    unsigned passive_valid;
    unsigned char guard_trigger_count, guard_trigger_count_prev;
    unsigned short passive_reserved;
    int passive_trigger_frame, no_rapid_frame_value;
    float passive_trigger_frame_mul, invalid_passive_speed;
    unsigned escape_passive_bits;
    int escape_frame, escape_passive_frames;
    float passive_roll_stick;
    unsigned final_bits;
    int final_actor_entry;
    float final_gauge, final_add_damage;
    AttackPattern pattern;
    unsigned mobility_bits, mobility_reserved;
    unsigned partner_bits, partner_work_id, partner_motion_id, partner_reserved;
    unsigned long partner_motion;
    Vec partner_position;
    unsigned partner_padding;
    unsigned motion_timing_bits, motion_list_flags;
    unsigned char list_xlu_start, list_xlu_end, list_cancel, list_no_stop_interp;
    float cancel_frame_unadjusted, cancel_frame_adjusted;
    unsigned timing_pad;
    unsigned object_hurt_flags,
        object_hurt_groups; // Group count for a supported layout, type offset for an unrecognized module.
    unsigned screen_flags, screen_reserved;
    XY render_xy, gameplay_xy;
    unsigned copy_sampled;
    int copied_kind;
    unsigned history_sampled, status_count, status_head, status_changing;
    int script_request, status_next, previous_kinds[4];
    AbsoluteDefinition absolute_definition;
    unsigned resource_sampled;
    int resource_count, resource_capacity, resource_padding;
    unsigned fly_options_flags;
    int attack_disable, escape_disable;
    XY damage_energy_speed;
    float fly_attack_speed_limit, fly_escape_speed_limit;
    unsigned fly_options_padding;
    unsigned dodge_work_flags;
    int dodge_penalty_timer, dodge_recovery_timer;
    float dodge_usage[4];
    int dodge_frame, dodge_xlu_work, dodge_normal_work;
    float dodge_rate_work;
    unsigned dodge_work_padding;
    unsigned smash_flags;
    int smash_loop_remaining, smash_loop_base, smash_loop_total, smash_keep;
    float smash_work, attack_power_mul;
    unsigned smash_padding;
    unsigned cliff_budget_flags;
    int cliff_air_frames;
    float cliff_hang_multiplier;
    unsigned cliff_budget_padding;
    unsigned capture_timer_valid;
    float capture_clatter_time;
    unsigned command_life_valid, command_life_getter, command_max_getter;
    int command_life_max, command_life[30];
    unsigned search_flags, search_capacity, search_configured, search_type;
    unsigned equipment_flags, attached_count, have_parent, object_shield_type;
    unsigned luma_flags, luma_owner;
    float luma_damage, luma_hp_max, luma_weak_percent;
    unsigned luma_reserved;
    unsigned item_hp_sampled, item_hp_reserved;
    float item_hp, item_hp_max;
    unsigned ink_sampled, ink_id;
    float ink_amount, ink_capacity, ink_shot, ink_bomb;
    unsigned long reaction_vtable;
    unsigned reaction_flags;
    int reaction_global_mode;
    struct ReactionBank {
        int mode;
        float reaction, power;
        int type;
    } reaction_banks[2];
    unsigned grab_flags, grab_capacity;
    unsigned long grab_type;
    unsigned cliff_mode_getter;
    int cliff_check_kind;
    unsigned cliff_search_sample;
    int cliff_search_selector;
    float cliff_search_facing, cliff_search_xy[8];
    unsigned cliff_search_padding;
    unsigned bow_fields;
    int bow_stage, bow_power;
    float bow_draw, bow_fraction, bow_angle;
    long bow_shot_number;
    ChargeBlendCall charge_blend;
    unsigned ink_projectile_fields;
    float projectile_power, projectile_ink, bomb_charge;
    unsigned fighter_ink_fields;
    float received_ink, ink_damage_multiplier;
    unsigned paint_table_offset;
    AttackFlagCall attack_flag_call;
    unsigned aerial_kind_valid;
    int aerial_kind;
    AerialChoice aerial_choice;
    unsigned aura_fields;
    int aura_charge;
    float aura_capacity, aura_power, aura_base_scale, aura_posture_scale;
    unsigned sun_charge_sampled;
    float sun_charge_ratio;
    CommandReadHistory command_reads;
    unsigned weapon_work_fields, work_link_owner, work_activation_founder;
    int work_initial_life, work_life;
    union {
        int hydrant_hp;
        int trampoline_int_0b;
    };
    union {
        int hydrant_wait;
        int trampoline_bounce_index;
    };
    int hydrant_shots, hydrant_int_0d;
    unsigned robin_work_valid, robin_sword_on;
    long robin_sword_points;
    unsigned metamon_flags;
    int metamon_owner_entry;
    unsigned metamon_source_item;
    int metamon_source_entry;
    unsigned long secondary_motion; // Upper bit marks a sampled fighter MotionModule.
};
// Wire layout consumed by bot/journal.py. Fail the build on drift.
static_assert(__builtin_offsetof(Object, kind) == 4);
static_assert(__builtin_offsetof(Object, entry) == 16);
static_assert(__builtin_offsetof(Object, pos) == 40);
static_assert(__builtin_offsetof(Object, stick_x) == 68);
static_assert(__builtin_offsetof(Object, stopped) == 76);
static_assert(__builtin_offsetof(Object, speed_x) == 80);
static_assert(__builtin_offsetof(Object, jumps_used) == 96);
static_assert(__builtin_offsetof(Object, ground_state) == 116);
static_assert(__builtin_offsetof(Object, damage_reaction_frame) == 296);
static_assert(__builtin_offsetof(Object, control_valid) == 1008);
static_assert(__builtin_offsetof(Object, sub_stick) == 1056);
static_assert(__builtin_offsetof(Object, identity_flags) == 1224);
static_assert(__builtin_offsetof(Header, sample_phase) == 128);
static_assert(__builtin_offsetof(Header, stage) == 80);
static_assert(__builtin_offsetof(Object, metamon_flags) == 2712 &&
              __builtin_offsetof(Object, metamon_source_item) == 2720 &&
              __builtin_offsetof(Object, secondary_motion) == 2728 && sizeof(Object) == 2736);
static_assert(__builtin_offsetof(Object, robin_work_valid) == 2692 &&
              __builtin_offsetof(Object, robin_sword_points) == 2704);
struct HurtPoint {
    unsigned owner, part;
    int status;
    Vec center;
    unsigned long bone;
    float radius;
    unsigned shape;
    Vec local_a, local_b, world_a, world_b;
    unsigned native_valid;
    Vec native_a, native_b;
    float native_radius;
    ShapeInput input;
    int part_status, reserved_hurt;
};
// Field widths and signs are from AttackData::store_l2c_table in build fd471eb4.
struct AttackRules {
    int growth, fixed, base;
    float trip, hitlag, sdi;
    unsigned long attribute;
    int rehit;
    short shield_damage;
    unsigned short category;
    unsigned char situation, part, lr, region, setoff, sound_level, sound_attr, target_lr;
    unsigned flags;
    float shield_setoff_mul;
    float ink_value;
    unsigned ink_padding;
};
struct Hitbox {
    unsigned owner, slot, shape, angle;
    unsigned long joint_hash;
    float radius, power;
    Vec local_a, local_b, world_a, world_b;
    Vec native_center;
    float module_size;
    unsigned native_type;
    Vec native_a, native_b;
    float native_radius;
    ShapeInput input;
    AttackRules rules;
};
static_assert(sizeof(AerialChoice) == 32 && sizeof(AttackFlagCall) == 40 &&
              sizeof(ChargeBlendCall) == 40 && sizeof(AttackRules) == 64 && sizeof(TerrainTouch) == 32 &&
              sizeof(Interaction) == 88 && sizeof(Header) == 192 && sizeof(Object) == 2736 &&
              sizeof(CommandRead) == 56 && sizeof(AttackPattern) == 184 && sizeof(Hitbox) == 312 &&
              sizeof(HurtPoint) == 248 && sizeof(JointQuery) == 32);
constexpr unsigned max_objects = 128, max_boxes = 256;
Header header;
Object objects[max_objects];
Hitbox boxes[max_boxes];
HurtPoint hurt_points[256];
HurtPoint object_hurt_points[128];
unsigned object_hurt_count;
JointQuery joint_queries[512];
struct StageLine {
    unsigned layer, group, index, attributes;
    XY a, b, normal;
    unsigned long token;
    int material;
    unsigned reserved;
};
static_assert(sizeof(StageLine) == 56);
StageLine lines[512];
struct Volume {
    unsigned owner, kind, group, slot;
    Vec center;
    float size;
    unsigned long node;
    unsigned native_type;
    Vec a, b;
    float radius;
    Vec basis[3];
    unsigned normalize_basis;
    ShapeInput input;
    float attack_multiplier, speed_multiplier, life_multiplier, attack_limit;
    struct GrabRules {
        Vec a, b;
        unsigned short capture_status, category_mask;
        unsigned char situation_mask, part_mask, constraint, valid;
    } grab;
};
static_assert(sizeof(Volume::GrabRules) == 32 && sizeof(Volume) == 280);
Volume volumes[128];
void** ground_manager;
unsigned long image_base;
void*** category_tables;
void** fighter_manager;
struct EntryScoreboard {
    unsigned valid, entries, rule, ditto_entries;
    struct Score {
        int stocks, deaths, self_destructs, credited_kos;
    } scores[8];
    struct Award {
        int beat_columns[8];
        unsigned last_death_self_destruct;
    } awards[8];
};
static_assert(sizeof(EntryScoreboard) == 432);
int beat_column(void* stats, unsigned entry) {
    int count = 0;
    for (unsigned group = 0; group < 3; ++group)
        count += at<int>(stats, 0xcc + group * 32 + entry * 4);
    return count;
}
EntryScoreboard read_entry_scoreboard(bool ready) {
    EntryScoreboard board{};
    if (!ready || !*fighter_manager)
        return board;
    auto manager = *fighter_manager;
    auto data = at<void*>(manager, 0);
    if (!data)
        return board;
    const unsigned count = at<unsigned>(data, 0xa0);
    if (!count || count > 8 ||
        !(__atomic_load_n(reinterpret_cast<unsigned char*>(image_base + 0x649d630), __ATOMIC_ACQUIRE) &
          1))
        return board;
    board.rule = *reinterpret_cast<unsigned char*>(image_base + 0x64548d2);
    unsigned found = 0;
    for (unsigned entry = 0; entry < 8; ++entry) {
        auto slot = fighter_entry(manager, entry);
        if (!slot)
            continue;
        const auto item = at<unsigned>(slot, 0x56a0);
        const auto source = at<unsigned>(slot, 0x56a4);
        if ((item >> 28) == 4 && source < 8 && source != entry) {
            for (unsigned i = 0; i < header.objects; ++i) {
                if (objects[i].id == item && objects[i].category == 4 && objects[i].kind == 332) {
                    board.ditto_entries |= 1u << entry;
                    break;
                }
            }
        }
        auto info = information(manager, entry);
        auto stats = at<void*>(info, 8);
        if (!stats)
            return {};
        auto& score = board.scores[entry];
        score.stocks = at<int>(stats, 0xc8);
        score.deaths = dead_count(info, -2);
        score.self_destructs = suicide_count(info, -2);
        auto& award = board.awards[entry];
        award.last_death_self_destruct = at<unsigned char>(stats, 0x183) != 0;
        for (unsigned i = 0; i < 8; ++i) {
            award.beat_columns[i] = beat_column(stats, i);
            score.credited_kos += award.beat_columns[i];
        }
        board.entries |= 1u << entry;
        ++found;
    }
    if (found != count)
        return {};
    board.valid = 1;
    return board;
}
unsigned long (*original)(void*);
using Task = unsigned long (*)(void*);
Task original_begin, original_collision;
unsigned long begin_count, collision_count, frame;
constexpr unsigned object_strides[]{0xf3d0, 0x3a00, 0x5fc0, 0x300, 0x2b0};
void** battle_slow;
struct RuntimeModule {
    void* object;
    unsigned state, padding;
    const char* image;
};
struct ModuleInfo {
    const char* name;
    unsigned long length;
    const RuntimeModule* module;
};
using ModuleCallback = void (*)(const ModuleInfo&);
unsigned long common_base;
void install_cliff_gates(unsigned long base);
void install_aerial_choice(unsigned long base);
void attack_module_loaded(const ModuleInfo& info);
unsigned long attack_module_bases[2];
void common_loaded(const ModuleInfo& info) {
    attack_module_loaded(info);
    if (info.length != 6 || __builtin_memcmp(info.name, "common", 6) || !info.module ||
        !info.module->object)
        return;
    auto base = at<unsigned long>(info.module->object, 0x20);
    const unsigned char id[] = {0x8b, 0xba, 0xcc, 0xde, 0xf4, 0x8f, 0xb9, 0x60,
                                0x6a, 0x61, 0xae, 0x13, 0x95, 0x4a, 0xef, 0xbd};
    if (base && at<unsigned>((void*)base, 0x10) == 0x304f524e &&
        at<unsigned>((void*)base, 0x28) == 0x54f000 &&
        !__builtin_memcmp((void*)(base + 0x40), id, sizeof(id)) &&
        __atomic_exchange_n(&common_base, base, __ATOMIC_ACQ_REL) != base) {
        install_cliff_gates(base);
        install_aerial_choice(base);
    }
}
void common_unloaded(const ModuleInfo& info) {
    if (info.length == 3 && !__builtin_memcmp(info.name, "fox", 3))
        __atomic_store_n(attack_module_bases, 0UL, __ATOMIC_RELEASE);
    if (info.length == 7 && !__builtin_memcmp(info.name, "inkling", 7))
        __atomic_store_n(attack_module_bases + 1, 0UL, __ATOMIC_RELEASE);
    if (info.length == 6 && !__builtin_memcmp(info.name, "common", 6))
        __atomic_store_n(&common_base, 0UL, __ATOMIC_RELEASE);
}
struct TermQuery {
    unsigned long begins, collisions, ends;
    unsigned fighter, site, term, enabled;
};
static_assert(sizeof(TermQuery) == 40);
TermQuery pending_queries[256], frame_queries[256];
unsigned query_count;
bool query_lock, query_overflow, query_armed;
using TermGetter = bool (*)(void*, int);
TermGetter original_term;
bool observe_term(void* work, int term) {
    const auto caller = reinterpret_cast<unsigned long>(__builtin_return_address(0));
    const bool result = original_term(work, term);
    const auto base = __atomic_load_n(&common_base, __ATOMIC_ACQUIRE);
    if (!base || caller - base < 4 || caller - base >= 0x54f000 ||
        !__atomic_load_n(&query_armed, __ATOMIC_ACQUIRE))
        return result;
    // Resolve the calling fighter at query time, including separate bodies that share an entry.
    unsigned fighter = ~0u;
    auto tables = *category_tables;
    if (tables && tables[0]) {
        auto table = tables[0];
        auto data = at<char*>(table, 8);
        unsigned count = at<unsigned>(table, 0x18);
        if (data && count <= 4096)
            for (unsigned slot = 0; slot < count; ++slot) {
                auto obj = data + slot * object_strides[0];
                if (at<unsigned char>(obj, 0x3a) <= 3 || (at<unsigned>(obj, 8) >> 16) != slot)
                    continue;
                auto acc = at<void*>(obj, 0x20);
                if (acc && at<void*>(acc, 0x50) == work) {
                    fighter = at<unsigned>(obj, 8);
                    break;
                }
            }
    }
    TermQuery q{__atomic_load_n(&begin_count, __ATOMIC_RELAXED),
                __atomic_load_n(&collision_count, __ATOMIC_RELAXED),
                __atomic_load_n(&frame, __ATOMIC_RELAXED),
                fighter,
                unsigned(caller - base - 4),
                unsigned(term),
                unsigned(result)};
    while (__atomic_test_and_set(&query_lock, __ATOMIC_ACQUIRE)) {
    }
    if (query_count < 256)
        pending_queries[query_count++] = q;
    else
        query_overflow = true;
    __atomic_clear(&query_lock, __ATOMIC_RELEASE);
    return result;
}
unsigned long on_begin(void* self) {
    __atomic_fetch_add(&begin_count, 1UL, __ATOMIC_RELAXED);
    return original_begin(self);
}
using NotifyHit = unsigned long (*)(void*, unsigned, unsigned, float, int, bool);
NotifyHit original_hit;
struct HitPose {
    unsigned long motion, slots;
    unsigned flags, kind;
    int status, situation;
    Vec position;
    float facing, animation, damage;
    unsigned guard, reserved;
};
struct HitSlot {
    unsigned flags, angle;
    float power, radius;
    Vec a, b;
    float stored_radius;
    unsigned group;
};
static_assert(sizeof(HitPose) == 64 && sizeof(HitSlot) == 48);
struct HitNotification {
    unsigned long sequence;
    unsigned object_a, object_b;
    float value;
    int argument;
    unsigned flag, timer;
    unsigned long begins, collisions, ends;
    unsigned source_kind, source_founder, owner;
    int owner_entry, target_entry;
    unsigned reserved;
    HitPose source, target, owner_pose;
    HitSlot slots[8];
};
static_assert(sizeof(HitNotification) == 656);
HitNotification pending_hits[128], frame_hits[128];
unsigned pending_count;
unsigned long hit_sequence;
bool hit_lock, pending_overflow;
void lock_hits() {
    while (__atomic_test_and_set(&hit_lock, __ATOMIC_ACQUIRE)) {
    }
}
void* current_object(unsigned id) {
    unsigned cat = id >> 28, slot = (id >> 16) & 0xfff;
    if (cat > 4 || !*category_tables)
        return nullptr;
    auto table = (*category_tables)[cat];
    if (!table || slot >= at<unsigned>(table, 0x18))
        return nullptr;
    auto data = at<char*>(table, 8);
    if (!data)
        return nullptr;
    auto obj = data + slot * object_strides[cat];
    if (at<unsigned>(obj, 8) != id || at<unsigned char>(obj, 0x3a) <= 3 || !at<void*>(obj, 0x20))
        return nullptr;
    return active(id) && accessor(id) == at<void*>(obj, 0x20) ? obj : nullptr;
}
unsigned read_shape(void*, Vec&, Vec&, float&);
using BlendMethod = unsigned long (*)(void*, int, float);
BlendMethod original_blend;
struct BlendRecord {
    void* module;
    unsigned owner;
    ChargeBlendCall call;
};
BlendRecord latest_blend[256];
bool blend_lock;

unsigned long observe_charge_blend(void* module, int bank, float ratio) {
    // The ten recovered projectile programs use interpolation bank zero.
    if (bank != 0 || at<unsigned long>(module, 0) != image_base + 0x405b3d0)
        return original_blend(module, bank, ratio);
    auto a = at<void*>(module, 8);
    auto data = at<void*>(module, 0xd8);
    if (!a || !data)
        return original_blend(module, bank, ratio);
    const unsigned id = at<unsigned>(a, 8);
    if (id >> 28 != 1)
        return original_blend(module, bank, ratio);
    const int low = at<int>(data, 0xf0);
    ChargeBlendCall call{low == -1 ? 1u : 3u,
                         low,
                         low == -1 ? -1 : at<int>(data, 0xf4),
                         ratio,
                         __atomic_load_n(&begin_count, __ATOMIC_RELAXED),
                         __atomic_load_n(&collision_count, __ATOMIC_RELAXED),
                         __atomic_load_n(&frame, __ATOMIC_RELAXED)};
    const auto result = original_blend(module, bank, ratio);
    while (__atomic_test_and_set(&blend_lock, __ATOMIC_ACQUIRE)) {
    }
    latest_blend[(id >> 16) & 255] = {module, id, call};
    __atomic_clear(&blend_lock, __ATOMIC_RELEASE);
    return result;
}

void read_charge_blend(Object& o, void* module) {
    while (__atomic_test_and_set(&blend_lock, __ATOMIC_ACQUIRE)) {
    }
    const auto sample = latest_blend[(o.id >> 16) & 255];
    __atomic_clear(&blend_lock, __ATOMIC_RELEASE);
    if (sample.owner == o.id && sample.module == module && sample.call.update == header.object_begins)
        o.charge_blend = sample.call;
}
void* primitive_for(char*, int, int);
void sample_hit_pose(void* obj, HitPose& pose, HitSlot* boxes) {
    if (!obj)
        return;
    auto a = at<void*>(obj, 0x20);
    unsigned cat = at<unsigned>(obj, 8) >> 28;
    pose.kind = at<unsigned>(obj, 12);
    pose.flags = 1;
    if (cat != 0 && cat != 1 && cat != 4)
        return;
    if (auto p = at<void*>(a, 0x38)) {
        if (auto pos = query<const Vec*>(p, 0x58)) {
            pose.position = *pos;
            pose.facing = query<float>(p, 0xa8);
            pose.flags |= 2;
        }
    }
    if (auto s = at<void*>(a, 0x40)) {
        pose.status = query<int>(s, 0x110);
        pose.situation = query<int>(s, 0x168);
        pose.flags |= 4;
    }
    if (auto m = at<void*>(a, 0x88)) {
        pose.motion = query<unsigned long>(m, 0x120) & 0xffffffffffUL;
        pose.animation = query<float>(m, 0x140);
        pose.flags |= 8;
    }
    if (cat == 0) {
        if (auto d = at<void*>(a, 0xa8)) {
            pose.damage = query<float>(d, 0xa8, 0);
            pose.flags |= 16;
        }
        if (auto s = at<void*>(a, 0x100)) {
            if (query<unsigned long>(s, 0x1a8) > 0) {
                int n = query<int>(s, 0x148, 0);
                if (n >= 0 && n <= 32) {
                    for (int i = 0; i < n; ++i)
                        if (query<bool>(s, 0x88, i, 0))
                            pose.guard |= 1u << i;
                    pose.flags |= 32;
                }
            }
        }
    }
    auto attack = at<void*>(a, 0xa0);
    if (!attack)
        return;
    auto n = query<unsigned long>(attack, 0x378);
    if (n > 64)
        return;
    pose.flags |= 64;
    for (unsigned i = 0; i < n; ++i) {
        if (!query<bool>(attack, 0xc8, int(i), false))
            continue;
        pose.slots |= 1UL << i;
        if (!boxes || i >= 8)
            continue;
        auto d = query<void*>(attack, 0x1e8, int(i), false);
        if (!d)
            continue;
        auto& box = boxes[i];
        box.power = at<float>(d, 0x20);
        box.radius = at<float>(d, 0x24);
        box.angle = at<unsigned>(d, 0x28);
        box.group = at<unsigned>(d, 0x100);
        box.flags = 1;
        if (at<unsigned long>(attack, 0) == image_base + 0x405b3d0) {
            int groups = at<int>(attack, 0x30);
            if (groups <= 0 || groups > 64 || box.group >= unsigned(groups))
                continue;
            auto primitive = primitive_for(at<char*>(attack, 0x28), int(box.group), i);
            auto tag = read_shape(primitive, box.a, box.b, box.stored_radius);
            if (tag == 0x40642b9)
                box.flags |= 2;
            if (tag == 0x40642f2)
                box.flags |= 4;
        }
    }
}
unsigned long notify_hit(void* manager, unsigned a, unsigned b, float value, int argument, bool flag) {
    HitNotification hit{};
    hit.object_a = a;
    hit.object_b = b;
    hit.value = value;
    hit.argument = argument;
    hit.flag = unsigned(flag);
    hit.timer = remaining();
    hit.begins = __atomic_load_n(&begin_count, __ATOMIC_RELAXED);
    hit.collisions = __atomic_load_n(&collision_count, __ATOMIC_RELAXED);
    hit.ends = __atomic_load_n(&frame, __ATOMIC_RELAXED);
    hit.source_kind = ~0u;
    hit.source_founder = ~0u;
    hit.owner = ~0u;
    hit.owner_entry = -1;
    hit.target_entry = -1;
    if (auto obj = current_object(a)) {
        sample_hit_pose(obj, hit.source, hit.slots);
        hit.source_kind = at<unsigned>(obj, 12);
        if ((a >> 28) == 1)
            hit.source_founder = founder(a);
        if ((a >> 28) == 0)
            hit.owner = a;
        else if ((a >> 28) == 1 || (a >> 28) == 4) {
            if (auto team = at<void*>(at<void*>(obj, 0x20), 0xd8))
                hit.owner = query<unsigned>(team, 0xa8);
        }
        if ((hit.owner >> 28) == 0 && current_object(hit.owner))
            hit.owner_entry = entry_id(hit.owner);
    }
    if (auto obj = current_object(b)) {
        sample_hit_pose(obj, hit.target, nullptr);
        if ((b >> 28) == 0)
            hit.target_entry = entry_id(b);
    }
    if (hit.owner == a)
        hit.owner_pose = hit.source;
    else if (hit.owner == b)
        hit.owner_pose = hit.target;
    else if (hit.owner_entry >= 0)
        sample_hit_pose(current_object(hit.owner), hit.owner_pose, nullptr);
    lock_hits();
    hit.sequence = ++hit_sequence;
    if (pending_count < 128)
        pending_hits[pending_count++] = hit;
    else
        pending_overflow = true;
    __atomic_clear(&hit_lock, __ATOMIC_RELEASE);
    return original_hit(manager, a, b, value, argument, flag);
}
unsigned long session;
using JournalOffset = long;
using JournalSession = unsigned long;
static_assert(sizeof(JournalOffset) == 8 && sizeof(JournalSession) == 8);
#include "journal_io.inc"
JournalFile journal{"sd:/libultimate/frame-map.bin", 256L * 1024 * 1024};
constexpr char enabled[] = "sd:/libultimate/frame-map.on";
JournalFile collision_journal{"sd:/libultimate/collision-map.bin", 256L * 1024 * 1024};
constexpr char collision_enabled[] = "sd:/libultimate/collision-map.on";
constexpr char pairs_marker[] = "sd:/libultimate/shape-tests.on";
struct ComparisonOutput {
    unsigned point[3], scalar, flags;
};
struct PairTest {
    ShapeInput first, second;
    unsigned long begins, collisions, ends;
    unsigned result, reserved;
    float first_radius, second_radius;
    unsigned route, padding;
    ComparisonOutput first_output, second_output;
};
static_assert(sizeof(PairTest) == 328);
struct FilterCheck {
    unsigned long begins, collisions, ends, first, second;
    unsigned first_self, first_target, second_self, second_target, accepted, reserved;
};
static_assert(sizeof(FilterCheck) == 64);
FilterCheck pending_filters[512], frame_filters[512];
unsigned pending_filter_count;
bool filter_overflow;
bool pairs_enabled, pairs_lock, pairs_overflow;
unsigned pending_pair_count;
PairTest pending_pairs[256], frame_pairs[256];
using ShapeTest = bool (*)(void*, void*);
ShapeTest original_shape_test;
struct ActiveTest {
    ActiveTest* next;
    void *thread, *first, *second;
    PairTest* test;
    unsigned measured;
    volatile unsigned first_bits, second_bits;
};
ActiveTest* active_tests;
struct InlineState {
    unsigned long gpr[31];
};
#include "attack_flag_calls.inc"
#include "aerial_choice.inc"
#include "command_reads.inc"
#include "cliff_queries.inc"
#include "contact_capture.inc"
#include "absolute_capture.inc"
#include "slot_mutations.inc"
#include "status_writes.inc"
// The named limit, interval and amount are read by the native routine before
// the damage-module call. At its return site x19 still holds the fighter.
unsigned magnifier_counts[4096];
void after_magnifier_damage(InlineState* ctx) {
    auto fighter = reinterpret_cast<void*>(ctx->gpr[19]);
    unsigned id = at<unsigned>(fighter, 8);
    if ((id >> 28) || !*category_tables)
        return;
    auto table = (*category_tables)[0];
    unsigned slot = id >> 16;
    if (!table || slot >= at<unsigned>(table, 0x18))
        return;
    auto data = at<char*>(table, 8);
    if (data && data + slot * object_strides[0] == fighter)
        __atomic_fetch_add(&magnifier_counts[slot], 1u, __ATOMIC_RELAXED);
}
void* thread_key() {
    void* key;
    asm volatile("mrs %0, tpidrro_el0" : "=r"(key));
    return key;
}
void capture_radii(InlineState* ctx, unsigned route, unsigned mask) {
    if (!__atomic_load_n(&pairs_enabled, __ATOMIC_ACQUIRE))
        return;
    void* thread = thread_key();
    void* first = reinterpret_cast<void*>(ctx->gpr[20]);
    void* second = reinterpret_cast<void*>(ctx->gpr[19]);
    const auto fp = reinterpret_cast<const char*>(ctx->gpr[29]);
    // These locals are passed by reference to the game's optional radius
    // callbacks. For same-kind pairs one slot is reused for both arguments.
    // The loader bundled with this profile saves only general-purpose
    // registers. Copy the native float bits here; evaluate them after return.
    const unsigned first_value = (mask & 1) ? at<unsigned>(fp - (route == 2 ? 0x38 : 0x24), 0) : 0;
    const unsigned second_value = (mask & 2) ? at<unsigned>(fp - (route == 2 ? 0x34 : 0x24), 0) : 0;
    while (__atomic_test_and_set(&pairs_lock, __ATOMIC_ACQUIRE)) {
    }
    for (auto node = active_tests; node; node = node->next) {
        if (node->thread != thread)
            continue;
        bool forward = node->first == first && node->second == second;
        bool reverse = node->first == second && node->second == first;
        if (forward || reverse) {
            if (mask & 1)
                (forward ? node->first_bits : node->second_bits) = first_value;
            if (mask & 2)
                (forward ? node->second_bits : node->first_bits) = second_value;
            node->measured |= mask;
            if (node->measured == 3)
                node->test->route = route;
        }
        break;
    }
    __atomic_clear(&pairs_lock, __ATOMIC_RELEASE);
}
void sphere_first(InlineState* c) {
    capture_radii(c, 1, 1);
}
void sphere_second(InlineState* c) {
    capture_radii(c, 1, 2);
}
void mixed_radii(InlineState* c) {
    capture_radii(c, 2, 3);
}
void capsule_first(InlineState* c) {
    capture_radii(c, 3, 1);
}
void capsule_second(InlineState* c) {
    capture_radii(c, 3, 2);
}
unsigned long shape_token(void* p) {
    auto token = (reinterpret_cast<unsigned long>(p) ^ session) * 0x9e3779b97f4a7c15UL;
    return token ^ (token >> 33);
}
void after_shape_filter(InlineState* c) {
    if (!__atomic_load_n(&pairs_enabled, __ATOMIC_ACQUIRE))
        return;
    auto a = reinterpret_cast<void*>(c->gpr[25]), b = reinterpret_cast<void*>(c->gpr[21]);
    while (__atomic_test_and_set(&pairs_lock, __ATOMIC_ACQUIRE)) {
    }
    if (pending_filter_count < 512) {
        // Inline observers preserve the game's SIMD registers. Keep these stores scalar.
        volatile auto& out = pending_filters[pending_filter_count++];
        out.begins = __atomic_load_n(&begin_count, __ATOMIC_RELAXED);
        out.collisions = __atomic_load_n(&collision_count, __ATOMIC_RELAXED);
        out.ends = __atomic_load_n(&frame, __ATOMIC_RELAXED);
        out.first = shape_token(a);
        out.second = shape_token(b);
        out.first_self = at<unsigned>(a, 8);
        out.first_target = at<unsigned>(a, 12);
        out.second_self = at<unsigned>(b, 8);
        out.second_target = at<unsigned>(b, 12);
        out.accepted = unsigned(c->gpr[0] & 1);
        out.reserved = 0;
    } else
        filter_overflow = true;
    __atomic_clear(&pairs_lock, __ATOMIC_RELEASE);
}
ShapeInput shape_input(void* p) {
    ShapeInput s{};
    if (!p)
        return s;
    s.token = shape_token(p);
    s.filter_self = at<unsigned>(p, 8);
    s.filter_target = at<unsigned>(p, 12);
    s.kind = at<int>(p, 0x80);
    const auto callback = at<unsigned long>(p, 0x28);
    if (callback)
        s.radius_callback |= 1;
    if (callback == image_base + 0x349600)
        s.radius_callback |= 2;
    const auto vt = at<unsigned long>(p, 0);
    if (vt != image_base + 0x40642b8 && vt != image_base + 0x40642f0) {
        s.kind = -1;
        return s;
    }
    if ((s.filter_self & 127) == 4) {
        if (auto descriptor = at<void*>(p, 0x20)) {
            s.radius_callback |= 4u | (unsigned(at<unsigned char>(descriptor, 0x31)) << 8);
        }
    }
    s.position = at<Vec>(p, 0x90);
    s.origin = at<Vec>(p, 0x10);
    s.delta = at<Vec>(p, 0xb0);
    s.radius = at<float>(p, 0xa0);
    if (vt == image_base + 0x40642b8) {
        s.scale = at<Vec>(p, 0x100);
        for (unsigned i = 0; i < 3; ++i)
            s.basis[i] = at<Vec>(p, 0xc0 + 16 * i);
        s.normalize_basis = at<unsigned char>(p, 0x110);
    }
    return s;
}
ComparisonOutput comparison_output(void* shape, const ShapeInput& input) {
    if (input.kind != 0 && input.kind != 2)
        return {};
    if (!input.token)
        return {};
    return {{at<unsigned>(shape, 0x60), at<unsigned>(shape, 0x64), at<unsigned>(shape, 0x68)},
            at<unsigned>(shape, 0x70),
            1};
}
ComparisonOutput after_comparison(void* shape, const ShapeInput& input, const ComparisonOutput& before) {
    if (!before.flags)
        return {};
    auto after = comparison_output(shape, input);
    if (before.point[0] != after.point[0] || before.point[1] != after.point[1] ||
        before.point[2] != after.point[2])
        after.flags |= 2;
    if (before.scalar != after.scalar)
        after.flags |= 4;
    return after;
}
bool observe_shape_test(void* a, void* b) {
    if (!__atomic_load_n(&pairs_enabled, __ATOMIC_ACQUIRE))
        return original_shape_test(a, b);
    PairTest test{shape_input(a), shape_input(b), __atomic_load_n(&begin_count, __ATOMIC_RELAXED),
                  __atomic_load_n(&collision_count, __ATOMIC_RELAXED),
                  __atomic_load_n(&frame, __ATOMIC_RELAXED)};
    ActiveTest node{nullptr, thread_key(), a, b, &test};
    while (__atomic_test_and_set(&pairs_lock, __ATOMIC_ACQUIRE)) {
    }
    node.next = active_tests;
    active_tests = &node;
    __atomic_clear(&pairs_lock, __ATOMIC_RELEASE);
    const auto before_a = comparison_output(a, test.first);
    const auto before_b = comparison_output(b, test.second);
    const bool result = original_shape_test(a, b);
    test.result = result;
    if (result) {
        test.first_output = after_comparison(a, test.first, before_a);
        test.second_output = after_comparison(b, test.second, before_b);
    }
    if (test.route) {
        test.first_radius = __builtin_bit_cast(float, static_cast<unsigned>(node.first_bits));
        test.second_radius = __builtin_bit_cast(float, static_cast<unsigned>(node.second_bits));
        if (test.first.kind == 2)
            test.first_radius *= test.first.scale.x;
        if (test.second.kind == 2)
            test.second_radius *= test.second.scale.x;
    }
    while (__atomic_test_and_set(&pairs_lock, __ATOMIC_ACQUIRE)) {
    }
    auto head = &active_tests;
    while (*head != &node)
        head = &(*head)->next;
    *head = node.next;
    if (pending_pair_count < 256)
        pending_pairs[pending_pair_count++] = test;
    else
        pairs_overflow = true;
    __atomic_clear(&pairs_lock, __ATOMIC_RELEASE);
    return result;
}
bool sampling;
struct SamplingLock {
    SamplingLock() {
        while (__atomic_test_and_set(&sampling, __ATOMIC_ACQUIRE)) {
        }
    }
    ~SamplingLock() { __atomic_clear(&sampling, __ATOMIC_RELEASE); }
};

Vec joint_position(unsigned id, unsigned long bone, Vec local) {
    const Simd4 input = {local.x, local.y, local.z, 0};
    Simd4 result = {};
    joint(id, bone, input, result);
    return {result[0], result[1], result[2]};
}
constexpr unsigned long joint_name_hash(const char* name) {
    unsigned crc = ~0u, count = 0;
    while (name[count]) {
        crc ^= static_cast<unsigned char>(name[count++]);
        for (unsigned bit = 0; bit < 8; ++bit)
            crc = (crc >> 1) ^ ((0u - (crc & 1)) & 0xedb88320u);
    }
    return (static_cast<unsigned long>(count) << 32) | ~crc;
}
constexpr unsigned long beam_joint(unsigned index) {
    if (!index)
        return joint_name_hash("attach");
    char name[] = "gbeam00";
    if (index < 10) {
        name[5] = '0' + index;
        name[6] = 0;
    } else {
        name[5] = '0' + index / 10;
        name[6] = '0' + index % 10;
    }
    return joint_name_hash(name);
}
static_assert(beam_joint(1) == 0x683a1099aUL && beam_joint(27) == 0x751cbc212UL);
void sample_joint(unsigned owner, unsigned long bone) {
    if (header.joint_count == 512) {
        header.joint_flags |= 2;
        return;
    }
    const Simd4 zero = {};
    const float missing = __builtin_nanf("");
    Simd4 world = {missing, missing, missing, 0};
    joint(owner, bone, zero, world);
    bool finite =
        __builtin_isfinite(world[0]) && __builtin_isfinite(world[1]) && __builtin_isfinite(world[2]);
    joint_queries[header.joint_count++] = {owner, finite, bone,
                                           finite ? Vec{world[0], world[1], world[2]} : Vec{}, 0};
}
void sample_model_joints() {
    // Group-zero hurt parts are collected consecutively by owner. Use the actual game hashes.
    unsigned first = 0;
    for (unsigned i = 0; i < header.hurt_points; ++i) {
        const auto& point = hurt_points[i];
        if (!i || hurt_points[i - 1].owner != point.owner)
            first = i;
        bool seen = false;
        for (unsigned j = first; j < i; ++j)
            if (hurt_points[j].bone == point.bone) {
                seen = true;
                break;
            }
        if (!seen && point.bone)
            sample_joint(point.owner, point.bone);
    }
    for (unsigned i = 0; i < header.objects; ++i) {
        const auto& o = objects[i];
        if (o.category == 1 && o.kind == 45) // WEAPON_KIND_SAMUS_GBEAM on 1.0.0
            for (unsigned j = 0; j <= 27; ++j)
                sample_joint(o.id, beam_joint(j));
    }
}
unsigned read_shape(void* primitive, Vec& a, Vec& b, float& radius) {
    a = {};
    b = {};
    radius = 0;
    if (!primitive)
        return 0;
    auto type = at<unsigned long>(primitive, 0);
    const unsigned tag = static_cast<unsigned>(type - image_base);
    if (type == image_base + 0x40642b8) {
        // The capsule's center getter reads A and half the segment delta.
        a = at<Vec>(primitive, 0x90);
        const Vec d = at<Vec>(primitive, 0xb0);
        b = {a.x + d.x, a.y + d.y, a.z + d.z};
        radius = at<float>(primitive, 0xa0);
        return tag | 1;
    }
    if (type == image_base + 0x40642f0) {
        // Sphere center getter returns primitive + 0x10. The game's collision
        // visualization also draws the segment from there to center + delta.
        a = at<Vec>(primitive, 0x10);
        const Vec d = at<Vec>(primitive, 0xb0);
        b = {a.x + d.x, a.y + d.y, a.z + d.z};
        radius = at<float>(primitive, 0xa0);
        return tag | 2;
    }
    return tag;
}
void* primitive_for(char* groups, int group, int slot) {
    if (!groups || group < 0)
        return nullptr;
    return at<void*>(groups + group * 0x2d0, 0x30 + slot * 8);
}
void volume_shape(Volume& v, void* primitive) {
    v.input = shape_input(primitive);
    v.native_type = read_shape(primitive, v.a, v.b, v.radius);
    if (!(v.native_type & 1))
        return;
    for (unsigned i = 0; i < 3; ++i)
        v.basis[i] = at<Vec>(primitive, 0xc0 + 16 * i);
    v.normalize_basis = at<unsigned char>(primitive, 0x110);
}
void read_searches(Object& obj, void* module) {
    obj.search_flags = 1;
    if (!module) {
        obj.search_flags |= 16;
        return;
    }
    obj.search_flags |= 2;
    const auto vt = at<unsigned long>(module, 0);
    if (vt >= image_base && vt - image_base <= 0xffffffffUL)
        obj.search_type = static_cast<unsigned>(vt - image_base);
    if (vt != image_base + 0x4061a50)
        return;
    obj.search_flags |= 4;
    const auto capacity = at<unsigned long>(module, 0x320);
    const auto groups = at<unsigned long>(module, 0x20);
    auto parts = at<char*>(module, 0x328), pool = at<char*>(module, 0x28);
    obj.search_configured = at<unsigned>(module, 0x330);
    if (capacity > 64 || groups > 256 || (capacity && !parts) || (groups && !pool))
        return;
    obj.search_capacity = static_cast<unsigned>(capacity);
    if (at<unsigned char>(module, 0x39a)) {
        obj.search_flags |= 8 | 16;
        return;
    }
    unsigned found = 0;
    for (unsigned slot = 0; slot < capacity; ++slot) {
        auto part = parts + slot * 0x60;
        if (!at<unsigned>(part, 0))
            continue;
        int group = at<int>(part, 0x50);
        if (group < 0 || static_cast<unsigned>(group) >= groups)
            return;
        auto primitive = primitive_for(pool, group, slot);
        if (!primitive || (at<unsigned>(primitive, 8) & 127) != 32)
            return;
        if (header.volumes == 128) {
            header.flags |= 128;
            return;
        }
        auto& v = volumes[header.volumes++];
        v = {obj.id,
             5,
             static_cast<unsigned>(group),
             slot,
             {},
             at<float>(part, 0x30),
             at<unsigned long>(part, 0x38)};
        volume_shape(v, primitive);
        v.center = (v.native_type & 1)
                       ? Vec{(v.a.x + v.b.x) * .5f, (v.a.y + v.b.y) * .5f, (v.a.z + v.b.z) * .5f}
                       : v.a;
        ++found;
    }
    if (found == obj.search_configured)
        obj.search_flags |= 16;
}
void read_object_hurt(Object& obj, void* h) {
    obj.object_hurt_flags = 1;
    if (!h) {
        obj.object_hurt_flags |= 8;
        return;
    }
    obj.object_hurt_flags |= 2;
    const auto type = at<unsigned long>(h, 0);
    // Both relocated tables share the group count, part count, status, and center implementations.
    if (type != image_base + 0x406bbd8 && type != image_base + 0x405e530) {
        if (type >= image_base && type - image_base <= 0xffffffffUL)
            obj.object_hurt_groups = static_cast<unsigned>(type - image_base);
        return;
    }
    obj.object_hurt_flags |= 4;
    const auto ng = at<unsigned long>(h, 0x58), np = at<unsigned long>(h, 0x68);
    auto groups = at<char*>(h, 0x60), parts = at<char*>(h, 0x70);
    auto pool = at<char*>(h, 0x28);
    auto pool_count = at<unsigned long>(h, 0x20);
    if (ng > 64 || np > 1024 || (ng && !groups) || (np && !parts))
        return;
    obj.object_hurt_groups = static_cast<unsigned>(ng);
    for (unsigned g = 0; g < ng; ++g) {
        auto group = groups + g * 0x38;
        const int first = at<short>(group, 4), count = at<short>(group, 6), index = at<int>(group, 0);
        if (!count)
            continue;
        if (count < 0 || count > 64 || first < 0 || static_cast<unsigned>(first + count) > np)
            return;
        for (int slot = 0; slot < count; ++slot) {
            if (object_hurt_count >= 128)
                return;
            auto& p = object_hurt_points[object_hurt_count++];
            p = {};
            p.owner = obj.id;
            p.part = slot;
            p.reserved_hurt = static_cast<int>(g) + 1;
            auto part = parts + (first + slot) * 0x50;
            p.part_status = at<int>(part, 0);
            p.status = query<int>(h, 0x148, slot, int(g));
            auto data = part + 8;
            p.local_a = at<Vec>(data, 0);
            p.local_b = at<Vec>(data, 12);
            p.radius = at<float>(data, 24);
            p.bone = at<unsigned long>(data, 32);
            p.shape = at<unsigned>(data, 52);
            auto primitive = index >= 0 && static_cast<unsigned>(index) < pool_count && pool_count <= 256
                                 ? primitive_for(pool, index, slot)
                                 : nullptr;
            p.native_valid = read_shape(primitive, p.native_a, p.native_b, p.native_radius);
            p.input = shape_input(primitive);
            if (p.native_valid & 3) {
                auto xyz = query<Simd4>(h, 0x1f0, slot, int(g));
                p.center = {xyz[0], xyz[1], xyz[2]};
            }
        }
    }
    obj.object_hurt_flags |= 8;
}
void read_boxes(unsigned id, void* attack) {
    if (!attack)
        return;
    unsigned long count = query<unsigned long>(attack, 0x378);
    if (count > 64) {
        header.flags |= 8;
        return;
    }
    for (int slot = 0; slot < int(count); ++slot) {
        if (!query<bool>(attack, 0xc8, slot, false))
            continue;
        if (header.boxes == max_boxes) {
            header.flags |= 4;
            return;
        }
        void* d = query<void*>(attack, 0x1e8, slot, false);
        if (!d) {
            header.flags |= 8;
            continue;
        }
        Hitbox& b = boxes[header.boxes++];
        b.owner = id;
        b.slot = slot;
        b.shape = at<unsigned char>(d, 0x73);
        b.angle = at<unsigned>(d, 0x28);
        b.joint_hash = at<unsigned long>(d, 0x48);
        b.radius = at<float>(d, 0x24);
        b.power = at<float>(d, 0x20);
        b.local_a = at<Vec>(d, 0);
        b.local_b = at<Vec>(d, 16);
        b.world_a = joint_position(id, b.joint_hash, b.local_a);
        b.world_b = b.world_a;
        if (b.shape == 2)
            b.world_b = joint_position(id, b.joint_hash, b.local_b);
        const auto center = query<Simd4>(attack, 0x1c8, slot, false);
        b.native_center = {center[0], center[1], center[2]};
        b.module_size = query<float>(attack, 0x110, slot, false);
        b.native_type = 0;
        b.native_a = {};
        b.native_b = {};
        b.native_radius = 0;
        void* primitive = nullptr;
        if (at<unsigned long>(attack, 0) == image_base + 0x405b3d0)
            primitive = primitive_for(at<char*>(attack, 0x28), at<int>(d, 0x100), slot);
        b.native_type = read_shape(primitive, b.native_a, b.native_b, b.native_radius);
        b.input = shape_input(primitive);
        b.rules = {at<int>(d, 0x2c),
                   at<int>(d, 0x30),
                   at<int>(d, 0x34),
                   at<float>(d, 0x38),
                   at<float>(d, 0x3c),
                   at<float>(d, 0x40),
                   at<unsigned long>(d, 0x58) & 0xffffffffffUL,
                   at<int>(d, 0x78),
                   at<short>(d, 0x74),
                   at<unsigned short>(d, 0x50),
                   at<unsigned char>(d, 0x52),
                   at<unsigned char>(d, 0x54),
                   at<unsigned char>(d, 0x6a),
                   at<unsigned char>(d, 0x71),
                   at<unsigned char>(d, 0x62),
                   at<unsigned char>(d, 0x60),
                   at<unsigned char>(d, 0x61),
                   at<unsigned char>(d, 0x53),
                   0,
                   0};
        constexpr unsigned flag_offsets[]{0x63, 0x64, 0x65, 0x66, 0x67, 0x68, 0x69, 0x6b, 0x6c, 0x6d,
                                          0x6e, 0x70, 0x72, 0x7c, 0x7d, 0x7e, 0x7f, 0x80, 0x81};
        b.rules.shield_setoff_mul = at<unsigned long>(attack, 0) == image_base + 0x405b3d0
                                        ? at<float>(d, 0xa8)
                                        : __builtin_nanf("");
        b.rules.ink_value = at<unsigned long>(attack, 0) == image_base + 0x405b3d0 ? at<float>(d, 0xc8)
                                                                                   : __builtin_nanf("");
        for (unsigned i = 0; i < sizeof(flag_offsets) / sizeof(unsigned); ++i) {
            if (at<unsigned char>(d, flag_offsets[i]))
                b.rules.flags |= 1u << i;
        }
    }
}
void read_grabs(unsigned id, void* grab) {
    if (grab && at<unsigned long>(grab, 0) == image_base + 0x405dca8) {
        const unsigned long count = at<unsigned long>(grab, 0x10);
        if (count > 64) {
            header.flags |= 128;
            return;
        }
        for (int slot = 0; slot < int(count); ++slot) {
            if (!query<bool>(grab, 0x78, slot))
                continue;
            if (header.volumes == 128) {
                header.flags |= 128;
                return;
            }
            auto p = query<Simd4>(grab, 0x98, slot);
            auto& v = volumes[header.volumes++];
            v = {id,
                 1,
                 0,
                 unsigned(slot),
                 {p[0], p[1], p[2]},
                 query<float>(grab, 0x80, slot),
                 query<unsigned long>(grab, 0xa8, slot)};
            if (auto data = query<void*>(grab, 0xa0, slot)) {
                v.grab = {at<Vec>(data, 0),
                          at<Vec>(data, 0x10),
                          at<unsigned short>(data, 0x30),
                          at<unsigned short>(data, 0x32),
                          at<unsigned char>(data, 0x34),
                          at<unsigned char>(data, 0x35),
                          at<unsigned char>(data, 0x38),
                          1};
            }
            volume_shape(v, primitive_for(at<char*>(grab, 0x70), 0, slot));
        }
    } else if (grab) {
        header.flags |= 128;
    }
}
void read_shield_group(unsigned id, unsigned kind, void* shield) {
    if (!shield)
        return;
    unsigned long groups = query<unsigned long>(shield, 0x1a8);
    if (groups > 32) {
        header.flags |= 128;
        return;
    }
    for (unsigned g = 0; g < groups; ++g) {
        int parts = query<int>(shield, 0x148, int(g));
        if (parts < 0 || parts > 64) {
            header.flags |= 128;
            return;
        }
        for (int slot = 0; slot < parts; ++slot) {
            if (!query<bool>(shield, 0x88, slot, int(g)))
                continue;
            if (header.volumes == 128) {
                header.flags |= 128;
                return;
            }
            auto p = query<Simd4>(shield, 0x198, slot, int(g));
            auto& v = volumes[header.volumes++];
            v = {id, kind, g, unsigned(slot), {p[0], p[1], p[2]}, 0, 0};
            auto vt = at<unsigned long>(shield, 0);
            if (vt == image_base + 0x4061d38 || vt == image_base + 0x4061f58 ||
                vt == image_base + 0x4062178) {
                int group = at<int>(at<char*>(shield, 0x18), g * 0x34);
                volume_shape(v, primitive_for(at<char*>(shield, 0x50), group, slot));
            } else {
                header.flags |= 128;
            }
            if (kind == 3 || kind == 4) {
                v.attack_multiplier = query<float>(shield, 0xf0, int(g));
                v.speed_multiplier = query<float>(shield, 0x100, int(g));
                v.life_multiplier = query<float>(shield, 0x110, int(g));
                v.attack_limit = query<float>(shield, 0x120, int(g));
            }
        }
    }
}
void read_terrain_contacts(Object& o, void* ground) {
    o.terrain_flags = 1u | (query<bool>(ground, 0x380) ? 2u : 0u);
    o.terrain_mask = query<unsigned>(ground, 0x408);
    o.terrain_moment_mask = query<unsigned>(ground, 0x410);
    o.terrain_ground_mask = query<unsigned>(ground, 0x400);
    for (unsigned id = 0; id < 8; ++id) {
        const unsigned flag = 1u << id;
        if (!(o.terrain_mask & flag))
            continue;
        auto& t = o.touches[id];
        // get_touch_line_raw takes an ID. The point, normal and material take its mask.
        t.line = reinterpret_cast<unsigned long>(query<const void*>(ground, 0x468, id));
        if (auto pos = query<const XY*>(ground, 0x420, flag)) {
            t.point = *pos;
            t.has_point = 1;
        }
        auto normal = query<Simd4>(ground, 0x3c0, flag);
        t.normal = {normal[0], normal[1]};
        t.material = query<int>(ground, 0x418, flag);
    }
}
[[gnu::noinline]] void read_pattern_weights(AttackPattern& result, void* common, void* alternate) {
    if (!common || !result.mode)
        return;
    auto table = static_cast<char*>(common) + 0x230;
    if (result.mode == 2) {
        if (!alternate)
            return;
        table = static_cast<char*>(alternate) + 0xe38;
    }
    auto begin = at<unsigned long>(table, 0), end = at<unsigned long>(table, 8);
    if (!begin || end < begin || end - begin != 10 * sizeof(float))
        return;
    float shield = at<float>(common, 0x248);
    if (!__builtin_isfinite(shield))
        return;
    for (unsigned i = 0; i < 10; ++i) {
        float w = at<float>(reinterpret_cast<void*>(begin), 4 * i);
        if (!__builtin_isfinite(w))
            return;
        result.weights[i] = w;
    }
    result.shield_weight = shield;
    result.flags |= 32;
}
[[gnu::noinline]] void read_stale_moves(AttackPattern& result, void* entry, int kind) {
    // The fighter's log getter selects the partner bank for a split Ice Climbers entry.
    bool partner = (kind == 0x4b || kind == 0x4c) && at<int>(entry, 0xc) >= 2 &&
                   at<int>(entry, 0x10) != kind && at<int>(entry, 0x14) == kind;
    auto data = at<char*>(entry, partner ? 0xf8 : 0xe8);
    if (!data)
        return;
    result.bank = partner;
    result.flags |= 64 | (at<unsigned char>(data, 0x3d70) ? 128 : 0);
    auto ring = data + 0x19c0;
    auto count = at<unsigned long>(ring, 0x10);
    auto capacity = at<unsigned long>(ring, 8);
    if (count > 9 || count > capacity)
        return;
    if (count) {
        auto first = at<unsigned long>(ring, 0x18);
        auto rows = at<char*>(ring, 0x28);
        if (!rows || first >= capacity || capacity > 9)
            return;
        for (unsigned i = 0; i < count; ++i) {
            auto row = rows + 0x1c * ((first + i) % capacity);
            result.moves[i] = {at<unsigned>(row, 0), at<int>(row, 4), at<unsigned char>(row, 0x14) != 0};
        }
    }
    result.count = static_cast<unsigned>(count);
    result.flags |= 2;
}
#include "camera_capture.inc"

// Kind zero is the absolute throw attack. The hit routine tests +0x138 before using it.
__attribute__((noinline)) void sample_absolute_definition(void* accessor_ptr, unsigned fighter_kind,
                                                          AbsoluteDefinition& out) {
    if (fighter_kind == 43) {
        if (auto work = at<void*>(accessor_ptr, 0x50)) {
            out.selector = query<long>(work, 0xb0, 0x100000be);
            out.flags |= 1;
        }
    }
    auto attack = at<void*>(accessor_ptr, 0xa0);
    if (!attack || at<unsigned long>(attack, 0) != image_base + 0x405b3d0)
        return;
    auto entry = at<const char*>(attack, 0x78);
    if (!entry)
        return;
    out.flags |= 2;
    if (!at<unsigned char>(entry, 0x138))
        return;
    out.flags |= 4;
    out.group = at<int>(entry, 0x130);
    out.attribute = at<unsigned long>(entry, 0x68);
    out.power = at<float>(entry, 0x30);
    out.angle = at<int>(entry, 0x38);
    out.growth = at<int>(entry, 0x3c);
    out.fixed = at<int>(entry, 0x40);
    out.base = at<int>(entry, 0x44);
}

void read_object(void* object) {
    unsigned id = at<unsigned>(object, 8), cat = id >> 28;
    if (cat > 4 || at<unsigned char>(object, 0x3a) <= 3)
        return;
    void* a = at<void*>(object, 0x20);
    if (!a || !active(id) || accessor(id) != a)
        return;
    if (header.objects == max_objects) {
        header.flags |= 2;
        return;
    }
    Object& o = objects[header.objects++];
    o = {};
    o.id = id;
    o.category = cat;
    o.kind = at<unsigned>(object, 12);
    if ((header.flags & 1) && cat == 0 && (o.kind == 7 || o.kind == 65))
        read_attack_flag(o, a);
    if ((header.flags & 1) && cat == 0) {
        read_aerial_choice(o, a);
        sample_command_reads(o, a);
    }
    o.entry = -1;
    o.stocks = -1;
    o.founder = ~0u;
    o.status = -1;
    o.situation = -1;
    if ((header.flags & 1) && cat == 0)
        sample_absolute_definition(a, o.kind, o.absolute_definition);
    if ((header.flags & 1) && cat == 0) {
        if (auto paint = at<void*>(a, 0x198)) {
            auto table = at<unsigned long>(paint, 0);
            if (table >= image_base && table - image_base <= 0xffffffffUL) {
                o.paint_table_offset = static_cast<unsigned>(table - image_base);
                if (at<unsigned long>(reinterpret_cast<void*>(table), 0x60) == image_base + 0x387a40 &&
                    at<unsigned long>(reinterpret_cast<void*>(table), 0x90) == image_base + 0x388800) {
                    o.received_ink = query<float>(paint, 0x60, 0x50000000u);
                    o.ink_damage_multiplier = query<float>(paint, 0x90);
                    o.fighter_ink_fields |= 4;
                }
            }
        }
    }
    if ((header.flags & 1) && cat == 0) {
        if (auto work = at<void*>(a, 0x50)) {
            auto table = at<void*>(work, 0);
            if (table && at<void*>(table, 0x108)) {
                bool copy = query<bool>(work, 0x108, 0x20000093);
                o.metamon_flags = 1u | (copy ? 2u : 0u);
                if (copy) {
                    auto team = at<void*>(a, 0xd8);
                    auto vtable = team ? at<void*>(team, 0) : nullptr;
                    if (vtable && at<void*>(vtable, 0xd8)) {
                        o.metamon_owner_entry = query<int>(team, 0xd8);
                        o.metamon_flags |= 4u;
                    }
                }
            }
        }
    }
    if ((header.flags & 1) && cat == 0 && o.kind == 55) {
        if (auto work = at<void*>(a, 0x50)) {
            o.resource_count = query<int>(work, 0x98, 0x100000b7);
            o.resource_sampled = 5;
        }
    }
    if ((header.flags & 1) && cat == 0 && (o.kind == 30 || o.kind == 31)) {
        if (auto work = at<void*>(a, 0x50)) {
            // The 1.0.0 break handler clears float 0x46 and writes the
            // no_shield_frame parameter to integer 0x100000b6.
            float health = query<float>(work, 0x58, 0x46);
            float maximum = query<float>(work, 0x248, 0x1018dfb2f4UL, 0xaedb85740UL);
            if (__builtin_isfinite(health) && __builtin_isfinite(maximum) && maximum > 0) {
                __builtin_memcpy(&o.resource_count, &health, sizeof(health));
                o.resource_capacity = query<int>(work, 0x98, 0x100000b6);
                __builtin_memcpy(&o.resource_padding, &maximum, sizeof(maximum));
                o.resource_sampled = 4;
            }
        }
    }
    if ((header.flags & 1) && cat == 0 && o.kind == 28) {
        if (auto work = at<void*>(a, 0x50)) {
            // In 1.0.0 Oil Panic's shoot handler clears instance floats 0x46 and 0x47.
            float fill = query<float>(work, 0x58, 0x46);
            float power = query<float>(work, 0x58, 0x47);
            __builtin_memcpy(&o.resource_count, &fill, sizeof(fill));
            __builtin_memcpy(&o.resource_capacity, &power, sizeof(power));
            o.resource_sampled = 3;
        }
    }
    if ((header.flags & 1) && cat == 0 && (o.kind == 0 || o.kind == 16 || o.kind == 48)) {
        if (auto work = at<void*>(a, 0x50)) {
            o.resource_count = query<int>(work, 0x98, 0x100000b2);
            // Mario's FLUDD charge frames and Sheik's stored needles use different native parameters.
            if (o.kind == 48) {
                // Villager's up/down aerial callbacks branch on this integer.
                o.resource_sampled = 2;
            } else {
                o.resource_capacity = o.kind == 0
                                          ? query<int>(work, 0x220, 0x1018dfb2f4UL, 0x17e41b2f1eUL)
                                          : query<int>(work, 0x220, 0xf899192aaUL, 0xe946909a7UL);
                o.resource_sampled = 1;
            }
        }
    }
    if ((header.flags & 1) && cat == 0 && o.kind == 6 && at<void*>(a, 0x50)) {
        o.copied_kind = kirby_copy_kind(a);
        o.copy_sampled = 1;
    }
    if ((header.flags & 1) && cat == 0 && (o.kind == 65 || (o.copy_sampled && o.copied_kind == 65))) {
        if (auto work = at<void*>(a, 0x50)) {
            o.ink_id = ink_work_id(o.kind);
            o.ink_amount = query<float>(work, 0x58, o.ink_id);
            o.ink_capacity = ink_max(object);
            o.ink_shot = ink_shot_cost(object);
            if (o.kind == 65)
                o.ink_bomb = ink_bomb_cost(object);
            o.ink_sampled = 1;
        }
    }
    if ((header.flags & 1) && (cat == 1 || cat == 4))
        read_object_hurt(o, at<void*>(a, 0xb0));
    if ((header.flags & 1) && cat == 4 && o.kind == 63) {
        if (auto work = at<void*>(a, 0x50)) {
            o.item_flags |= 16;
            if (query<bool>(work, 0x108, 0x20000000))
                o.item_flags |= 32;
        }
    }
    if ((header.flags & 1) && cat == 1 && (o.kind == 388 || o.kind == 389)) {
        if (auto work = at<void*>(a, 0x50)) {
            const bool bomb = o.kind == 389;
            o.ink_projectile_fields = bomb ? 3 : 1;
            o.projectile_power = query<float>(work, 0x58, bomb ? 7 : 3);
            o.projectile_ink = query<float>(work, 0x58, bomb ? 8 : 4);
            if (bomb)
                o.bomb_charge = query<float>(work, 0x58, 4);
        }
    }
    if (header.flags & 1)
        read_searches(o, at<void*>(a, 0xe0));
    if ((header.flags & 1) && cat == 1 && o.kind == 230) {
        auto work = at<void*>(a, 0x50), damage = at<void*>(a, 0xa8);
        if (work && damage) {
            o.luma_flags =
                1 | (luma_is_weak(a) ? 2u : 0u) | (query<bool>(work, 0x108, 0x20000006) ? 4u : 0u);
            o.luma_damage = query<float>(damage, 0xa8, 0);
            o.luma_hp_max = query<float>(work, 0x248, 0xaa3c06ee2UL, 0x2bcf8826cUL);
            o.luma_weak_percent = query<float>(work, 0x248, 0xaa3c06ee2UL, 0xc9a4b5a74UL);
            // WeaponSpecializer_RosettaTico::owner_module_accessor reads this instance extension.
            if (auto ext = query<void*>(work, 0xb0, 0x10000009)) {
                if (auto owner = at<void*>(ext, 0x78)) {
                    const auto parent = at<unsigned>(owner, 8);
                    if (parent >> 28 == 0 && active(parent) && accessor(parent) == owner) {
                        o.luma_flags |= 8;
                        o.luma_owner = parent;
                    }
                }
            }
        }
    }
    if ((header.flags & 1) && cat == 0) {
        if (auto items = at<void*>(a, 0xc8)) {
            o.equipment_flags |= 1;
            o.attached_count = query<unsigned>(items, 0x1f0);
            if (query<bool>(items, 0x1e0, 100))
                o.equipment_flags |= 2;
        }
    }
    if ((header.flags & 1) && cat == 4) {
        if (auto work = at<void*>(a, 0x50)) {
            o.item_hp = query<float>(work, 0x58, 9);
            o.item_hp_max = query<float>(work, 0x58, 10);
            o.item_hp_sampled = 1;
        }
        if (auto links = at<void*>(a, 0xd0)) {
            o.equipment_flags |= 4;
            if (query<bool>(links, 0x70, 4)) {
                o.equipment_flags |= 8;
                o.have_parent = query<unsigned>(links, 0x80, 4, false);
            }
        }
    }
    if ((header.flags & 1) && (cat == 1 || cat == 4)) {
        o.grab_flags = 1;
        if (auto grab = at<void*>(a, 0x158)) {
            o.grab_flags |= 2;
            const auto vt = at<unsigned long>(grab, 0);
            if (vt >= image_base && vt - image_base <= 0xffffffffUL)
                o.grab_type = vt - image_base;
            if (vt == image_base + 0x405dca8) {
                const auto capacity = at<unsigned long>(grab, 0x10);
                if (capacity <= 64) {
                    o.grab_flags |= 4;
                    o.grab_capacity = unsigned(capacity);
                }
                read_grabs(id, grab);
            }
        }
        o.equipment_flags |= 16;
        if (auto shield = at<void*>(a, 0x100)) {
            o.equipment_flags |= 32;
            const auto vt = at<unsigned long>(shield, 0);
            if (vt >= image_base && vt - image_base <= 0xffffffffUL)
                o.object_shield_type = unsigned(vt - image_base);
            if (vt == image_base + 0x4061d38)
                read_shield_group(id, 2, shield);
        }
    }
    auto posture = at<void*>(a, 0x38);
    if (posture) {
        if (auto p = query<const Vec*>(posture, 0x58)) {
            o.pos = *p;
            if (header.flags & 1)
                read_screen_point(o);
        }
        o.facing = query<float>(posture, 0xa8);
    }
    if (cat == 0 || cat == 1 || cat == 4) {
        if (header.flags & 1) {
            if (auto model = at<void*>(a, 0x78))
                o.screen_flags |= 1u | (query<bool>(model, 0x1b0) ? 2u : 0u);
            if (auto vis = at<void*>(a, 0x150))
                o.screen_flags |= 4u | (query<bool>(vis, 0xd0) ? 8u : 0u);
        }
        if (auto status = at<void*>(a, 0x40)) {
            o.status = query<int>(status, 0x110);
            o.situation = query<int>(status, 0x168);
            if (cat == 0 && (header.flags & 1) &&
                at<unsigned long>(status, 0) == image_base + 0x406d9f8) {
                auto ring = at<void*>(status, 0x80);
                if (ring && at<unsigned long>(ring, 8) == 4 && at<unsigned long>(ring, 0x10) <= 4 &&
                    at<unsigned long>(ring, 0x18) < 4 && at<void*>(ring, 0x28)) {
                    o.history_sampled = 1;
                    o.status_count = at<unsigned long>(ring, 0x10);
                    o.status_head = at<unsigned long>(ring, 0x18);
                    o.script_request = query<int>(status, 0x60);
                    o.status_next = query<int>(status, 0x118);
                    o.status_changing = query<bool>(status, 0x140);
                    for (unsigned i = 0; i < o.status_count; i++)
                        o.previous_kinds[i] = query<int>(status, 0x148, i);
                }
            }
            if (cat == 4)
                o.item_flags |= 4;
        }
        if (auto motion = at<void*>(a, 0x88)) {
            o.motion = query<unsigned long>(motion, 0x120) & 0xffffffffffUL;
            if (cat == 0)
                o.secondary_motion =
                    (1UL << 63) | (query<unsigned long>(motion, 0x2b8) & 0xffffffffffUL);
            o.motion_frame = query<float>(motion, 0x140);
            o.motion_rate = query<float>(motion, 0x128);
            o.native_previous_frame = query<float>(motion, 0x148);
            o.motion_end_frame = query<int>(motion, 0x160);
            o.playback_flags = 1;
            if (query<bool>(motion, 0x1a0))
                o.playback_flags |= 2;
            if (query<bool>(motion, 0x1a8))
                o.playback_flags |= 4;
            if (query<bool>(motion, 0x1d0))
                o.playback_flags |= 8;
            if (cat == 0 && (header.flags & 1) && o.status >= 0 && o.motion != 0x7fb997a80UL &&
                o.kind < 0x51 && at<int>(motion, 0x298) == static_cast<int>(o.kind)) {
                // The 1.0.0 getter reads the fighter's 28-byte script/extra section.
                // Check its record before using the native routines, which assume it exists.
                auto record = query<unsigned char*>(motion, 0x5a0, o.motion);
                if (record && at<unsigned long>(record, 0) == o.motion && record[0x13] <= 3 &&
                    at<unsigned>(record, 0x14) == 28) {
                    const unsigned count = record[0x13];
                    const unsigned char* extra = record + 0x18 + ((9 * count + 3) & ~3u) + 24;
                    o.motion_list_flags = at<unsigned short>(record, 0x10);
                    o.list_xlu_start = extra[0];
                    o.list_xlu_end = extra[1];
                    o.list_cancel = extra[2];
                    o.list_no_stop_interp = extra[3];
                    using Lookup = float (*)(void*, unsigned long, bool);
                    using Test = bool (*)(void*, int, bool);
                    const auto lookup = reinterpret_cast<Lookup>(image_base + 0x580d90);
                    const auto test = reinterpret_cast<Test>(image_base + 0x581040);
                    o.cancel_frame_unadjusted = lookup(motion, o.motion, false);
                    o.cancel_frame_adjusted = lookup(motion, o.motion, true);
                    o.motion_timing_bits =
                        1u | (test(motion, -1, false) ? 2u : 0u) | (test(motion, -1, true) ? 4u : 0u);
                }
            }
        }
        if (auto stop = at<void*>(a, 0x90)) {
            o.stopped = query<bool>(stop, 0x88);
            o.timing_flags = 1;
            if (query<bool>(stop, 0x98))
                o.timing_flags |= 2;
            if (query<bool>(stop, 0xa0))
                o.timing_flags |= 4;
            if (query<bool>(stop, 0x90))
                o.timing_flags |= 8;
            o.hit_stop_real_frame = query<int>(stop, 0xb8);
            o.item_stop = query<int>(stop, 0x70);
            o.other_stop = query<int>(stop, 0x58);
        }
        if (auto k = at<void*>(a, 0x68)) {
            o.speed_x = query<float>(k, 0xc8, 1);
            o.speed_y = query<float>(k, 0xd0, 1);
            if (cat == 4)
                o.item_flags |= 8;
            o.kinetic_valid = 1;
            o.kinetic_type = query<int>(k, 0x120);
            const int masks[] = {2, 4, 8, 16, -1}; // Damage, extern, ground, extern2, all.
            for (unsigned i = 0; i < 5; ++i)
                o.kinetic_sums[i] = {query<float>(k, 0xc8, masks[i]), query<float>(k, 0xd0, masks[i])};
        }
    }
    if (cat == 0 || cat == 1 || cat == 4) {
        if ((header.flags & 1) &&
            ((cat == 1 && o.kind == 31) || (cat == 0 && o.kind == 2 && o.status == 416))) {
            auto work = at<void*>(a, 0x50);
            auto vt = work ? at<void*>(work, 0) : nullptr;
            if (vt && at<unsigned long>(vt, 0x58) == image_base + 0x29e1050 &&
                at<unsigned long>(vt, 0x98) == image_base + 0x29e1190) {
                auto arrays = at<void**>(work, 0x18);
                auto instance = arrays ? arrays[0] : nullptr;
                auto status_work = arrays ? arrays[1] : nullptr;
                if (cat == 0 && status_work && at<void*>(status_work, 0x10) &&
                    at<unsigned long>(status_work, 8) > 7 && at<void*>(status_work, 0x20) &&
                    at<unsigned long>(status_work, 0x18) > 5) {
                    o.bow_draw = query<float>(work, 0x58, 0x01000007);
                    o.bow_stage = query<int>(work, 0x98, 0x11000005);
                    o.bow_fields |= 1;
                }
                if (cat == 1 && instance) {
                    if (at<void*>(instance, 0x10) && at<unsigned long>(instance, 8) > 4) {
                        o.bow_fraction = query<float>(work, 0x58, 3);
                        o.bow_angle = query<float>(work, 0x58, 4);
                        o.bow_fields |= 2;
                    }
                    if (at<void*>(instance, 0x20) && at<unsigned long>(instance, 0x18) > 9) {
                        o.bow_shot_number = query<long>(work, 0xb0, 0x10000009);
                        o.bow_fields |= 4;
                    }
                    if (at<void*>(instance, 0x30) && at<unsigned long>(instance, 0x28) > 0 &&
                        at<unsigned long>(vt, 0x108) == image_base + 0x29e1490) {
                        o.bow_fields |= 8u | (query<bool>(work, 0x108, 0x20000006) ? 16u : 0u);
                    }
                    if (o.status == 1 && status_work && at<void*>(status_work, 0x20) &&
                        at<unsigned long>(status_work, 0x18) > 0) {
                        o.bow_power = query<int>(work, 0x98, 0x11000000);
                        o.bow_fields |= 32;
                    }
                }
            }
        }
        if ((header.flags & 1) && ((cat == 0 && o.kind == 50) || (cat == 1 && o.kind == 237))) {
            const unsigned index = cat == 0 ? 0x52 : 8;
            auto work = at<void*>(a, 0x50);
            auto vt = work ? at<void*>(work, 0) : nullptr;
            if (vt && at<unsigned long>(vt, 0x58) == image_base + 0x29e1050) {
                auto arrays = at<void**>(work, 0x18);
                auto instance = arrays ? arrays[0] : nullptr;
                if (instance && at<void*>(instance, 0x10) && at<unsigned long>(instance, 8) > index) {
                    o.sun_charge_ratio = query<float>(work, 0x58, index);
                    o.sun_charge_sampled = 1;
                }
            }
        }
        if ((header.flags & 1) && cat == 1) {
            auto work = at<void*>(a, 0x50);
            auto vt = work ? at<void*>(work, 0) : nullptr;
            if (vt && at<unsigned long>(vt, 0x98) == image_base + 0x29e1190) {
                auto arrays = at<void**>(work, 0x18);
                auto instance = arrays ? arrays[0] : nullptr;
                if (instance && at<void*>(instance, 0x20) && at<unsigned long>(instance, 0x18) > 5) {
                    o.weapon_work_fields = 1;
                    o.work_link_owner = query<unsigned>(work, 0x98, 0x10000000);
                    o.work_activation_founder = query<unsigned>(work, 0x98, 0x10000001);
                    o.work_initial_life = query<int>(work, 0x98, 0x10000004);
                    o.work_life = query<int>(work, 0x98, 0x10000005);
                    if (o.kind == 319 && at<unsigned long>(instance, 0x18) > 0xd) {
                        o.weapon_work_fields |= 4;
                        o.trampoline_int_0b = query<int>(work, 0x98, 0x1000000b);
                        o.trampoline_bounce_index = query<int>(work, 0x98, 0x1000000a);
                        o.hydrant_shots = query<int>(work, 0x98, 0x1000000c);
                        o.hydrant_int_0d = query<int>(work, 0x98, 0x1000000d);
                    }
                    if (o.kind == 320 && at<unsigned long>(instance, 0x18) > 0xd) {
                        o.weapon_work_fields |= 2;
                        o.hydrant_hp = query<int>(work, 0x98, 0x1000000a);
                        o.hydrant_wait = query<int>(work, 0x98, 0x1000000b);
                        o.hydrant_shots = query<int>(work, 0x98, 0x1000000c);
                        o.hydrant_int_0d = query<int>(work, 0x98, 0x1000000d);
                    }
                }
            }
        }
        const bool copied_punch = o.copy_sampled && o.copied_kind == 1;
        const bool copied_charge_shot = o.copy_sampled && (o.copied_kind == 3 || o.copied_kind == 4);
        if ((header.flags & 1) && ((cat == 0 && o.kind == 44) || (cat == 1 && o.kind == 180))) {
            auto work = at<void*>(a, 0x50);
            auto vt = work ? at<void*>(work, 0) : nullptr;
            if (vt && at<unsigned long>(vt, 0x58) == image_base + 0x29e1050 &&
                at<unsigned long>(vt, 0x98) == image_base + 0x29e1190) {
                auto arrays = at<void**>(work, 0x18);
                auto instance = arrays ? arrays[0] : nullptr;
                if (instance && at<void*>(instance, 0x10) && at<void*>(instance, 0x20) &&
                    at<unsigned long>(instance, 8) > (cat == 0 ? 0x46u : 0xcu) &&
                    at<unsigned long>(instance, 0x18) > (cat == 0 ? 0xb2u : 0xdu)) {
                    o.aura_fields = cat == 0 ? 1 : 2;
                    o.aura_power = query<float>(work, 0x58, cat == 0 ? 0x46 : 0xb);
                    o.aura_charge = query<int>(work, 0x98, cat == 0 ? 0x100000b2 : 0x10000009);
                    if (cat == 0) {
                        o.aura_capacity = query<float>(work, 0x240, 0xf899192aaUL, 0x1008b0a33dUL);
                        if (query<bool>(work, 0x108, 0x200000c7))
                            o.aura_fields |= 4;
                    } else {
                        o.aura_capacity = query<int>(work, 0x98, 0x1000000d);
                        o.aura_base_scale = query<float>(work, 0x58, 0xc);
                        if (auto posture = at<void*>(a, 0x38)) {
                            o.aura_posture_scale = query<float>(posture, 0x110);
                            o.aura_fields |= 8;
                        }
                    }
                }
            }
        }
        if ((header.flags & 1) && cat == 1 && o.kind == 406) {
            auto work = at<void*>(a, 0x50);
            auto vt = work ? at<void*>(work, 0) : nullptr;
            if (vt && at<unsigned long>(vt, 0x98) == image_base + 0x29e1190) {
                auto arrays = at<void**>(work, 0x18);
                auto instance = arrays ? arrays[0] : nullptr;
                if (instance && at<void*>(instance, 0x20) && at<unsigned long>(instance, 0x18) > 0xa) {
                    // The 1.0.0 C4 constructor stores life_frame in 9. The
                    // detonation request stores startup_explosion_frame in 10.
                    o.charge_count = query<int>(work, 0x98, 0x1000000a);
                    o.charge_capacity_int = query<int>(work, 0x98, 0x10000009);
                    o.charge_flags = 1024;
                }
            }
            if (auto links = at<void*>(a, 0xd0)) {
                o.interaction.flags |= 4;
                if (query<bool>(links, 0x70, 4)) {
                    o.interaction.flags |= 8;
                    o.interaction.parent = query<unsigned>(links, 0x80, 4, false);
                }
            }
        }
        bool shadow_ball = o.kind == 25 || (o.copy_sampled && o.copied_kind == 25);
        bool blade_status = ((o.kind == 26 || o.kind == 27) &&
                             (o.status == 416 || (o.status >= 421 && o.status <= 426))) ||
                            (o.copy_sampled && (o.copied_kind == 26 || o.copied_kind == 27) &&
                             o.status >= 686 && o.status <= 693);
        if ((header.flags & 1) && cat == 0 && blade_status) {
            auto work = at<void*>(a, 0x50);
            auto vt = work ? at<void*>(work, 0) : nullptr;
            auto arrays = work ? at<void**>(work, 0x18) : nullptr;
            auto bank = arrays ? arrays[1] : nullptr;
            if (vt && bank && at<unsigned long>(vt, 0x58) == image_base + 0x29e1050 &&
                at<void*>(bank, 0x10) && at<unsigned long>(bank, 8) > 7) {
                o.shot_charge = query<float>(work, 0x58, 0x01000007);
                o.charge_flags = 2048;
            }
        }
        if ((header.flags & 1) && cat == 0 && o.kind == 33) {
            auto work = at<void*>(a, 0x50);
            auto vt = work ? at<void*>(work, 0) : nullptr;
            auto arrays = work ? at<void**>(work, 0x18) : nullptr;
            auto instance = arrays ? arrays[0] : nullptr;
            if (vt && at<unsigned long>(vt, 0x98) == image_base + 0x29e1190 && instance &&
                at<void*>(instance, 0x20) && at<unsigned long>(instance, 0x18) > 0xb5) {
                // 1.0.0's Waft handler reads adjacent count and level at main+0xdd1218.
                o.charge_count = query<int>(work, 0x98, 0x100000b4);
                o.charge_capacity_int = query<int>(work, 0x98, 0x100000b5);
                o.charge_flags = 4096;
            }
        }
        if ((header.flags & 1) && cat == 0 && (shadow_ball || o.kind == 28)) {
            auto work = at<void*>(a, 0x50);
            auto vt = work ? at<void*>(work, 0) : nullptr;
            if (vt && at<unsigned long>(vt, 0x98) == image_base + 0x29e1190) {
                auto arrays = at<void**>(work, 0x18);
                auto instance = arrays ? arrays[0] : nullptr;
                if (instance && at<void*>(instance, 0x20) && at<unsigned long>(instance, 0x18) > 0xb2) {
                    // The two fighter modules use the same instance slot for different values.
                    o.charge_count = query<int>(work, 0x98, 0x100000b2);
                    if (shadow_ball) {
                        o.charge_capacity_float =
                            query<float>(work, 0x240, 0xf899192aaUL, 0x1008b0a33dUL);
                        o.charge_flags = 256;
                    } else {
                        o.charge_flags = 512;
                    }
                }
            }
        }
        if ((header.flags & 1) && cat == 0 && (o.kind == 8 || o.kind == 19) &&
            (o.status == 417 || o.status == 423 || o.status == 424 || o.status == 425)) {
            auto work = at<void*>(a, 0x50);
            auto vt = work ? at<void*>(work, 0) : nullptr;
            if (vt && at<unsigned long>(vt, 0x98) == image_base + 0x29e1190) {
                auto arrays = at<void**>(work, 0x18);
                auto status_work = arrays ? arrays[1] : nullptr;
                if (status_work && at<void*>(status_work, 0x20) &&
                    at<unsigned long>(status_work, 0x18) > 5) {
                    o.charge_count = query<int>(work, 0x98, 0x11000005);
                    o.charge_flags |= 16;
                    if (o.status == 425 && at<void*>(status_work, 0x30) &&
                        at<unsigned long>(status_work, 0x28) > 0 &&
                        at<unsigned long>(vt, 0x108) == image_base + 0x29e1490) {
                        o.charge_flags |= 32;
                        if (query<bool>(work, 0x108, 0x21000015))
                            o.charge_flags |= 64;
                        if (query<bool>(work, 0x108, 0x2100000f))
                            o.charge_flags |= 128;
                    }
                }
            }
        }
        if ((cat == 0 &&
             (o.kind == 1 || o.kind == 3 || o.kind == 4 || copied_punch || copied_charge_shot)) ||
            (cat == 1 && o.kind == 37)) {
            if (auto work = at<void*>(a, 0x50)) {
                auto vt = at<void*>(work, 0);
                // These getters select the instance array through WorkModule + 0x18.
                if (at<unsigned long>(vt, 0x58) == image_base + 0x29e1050 &&
                    at<unsigned long>(vt, 0x98) == image_base + 0x29e1190) {
                    auto arrays = at<void**>(work, 0x18);
                    auto instance = arrays ? arrays[0] : nullptr;
                    if (instance && cat == 0 && at<void*>(instance, 0x20) &&
                        at<unsigned long>(instance, 0x18) > 0xb3) {
                        o.charge_count = query<int>(work, 0x98, 0x100000b3);
                        if (o.kind == 1 || copied_punch) {
                            // Both punch loops compare the stored count with this integer parameter.
                            o.charge_capacity_int =
                                query<int>(work, 0x220, 0xf899192aaUL, 0x1008b0a33dUL);
                            o.charge_flags |= 4;
                            auto status_work = arrays[1];
                            if (o.status == (copied_punch ? 530 : 448) && status_work &&
                                at<void*>(status_work, 0x20) &&
                                at<unsigned long>(status_work, 0x18) > 8) {
                                o.punch_power_add = query<int>(work, 0x98, 0x11000008);
                                o.charge_flags |= 8;
                            }
                        } else {
                            o.charge_capacity_int =
                                query<int>(work, 0x220, 0xf899192aaUL, 0x1204acf3aeUL);
                            o.charge_capacity_float =
                                query<float>(work, 0x240, 0xf899192aaUL, 0x1204acf3aeUL);
                            o.charge_flags |= 1;
                        }
                    }
                    if (instance && cat == 1 && at<unsigned long>(instance, 8) > 3) {
                        o.shot_charge = query<float>(work, 0x58, 3);
                        o.charge_flags |= 2;
                    }
                }
            }
        }
        if (auto ground = at<void*>(a, 0x58))
            read_terrain_contacts(o, ground);
        if (auto team = at<void*>(a, 0xd8)) {
            o.team_valid = 1;
            o.team = query<int>(team, 0x50);
            o.hit_team = query<int>(team, 0x78);
            o.team_owner = query<unsigned>(team, 0xa8);
        }
        if (auto attack = at<void*>(a, 0xa0)) {
            if (header.flags & 1) {
                if (at<unsigned long>(attack, 0) == image_base + 0x405b3d0) {
                    if (cat == 1)
                        read_charge_blend(o, attack);
                    if (cat == 0) {
                        o.attack_power_mul = query<float>(attack, 0x1f8);
                        o.smash_flags |= 1;
                    }
                    float multiplier = at<float>(attack, 0x20c);
                    if (__builtin_isfinite(multiplier)) {
                        o.pattern.multiplier = multiplier;
                        o.pattern.flags |= 4;
                    }
                }
                if (cat == 0 || cat == 1) {
                    o.pattern.kind = query<int>(object, 0x250);
                    o.pattern.flags |= 16;
                }
            }
            o.infliction = query<unsigned>(attack, 0x3a8);
            o.infliction_status = query<unsigned>(attack, 0x3b8);
            read_boxes(id, attack);
        }
    }
    if (cat == 1)
        o.founder = founder(id);
    if (cat == 0) {
        if (o.kind == 48 || o.kind == 70) {
            if (auto work = at<void*>(a, 0x50)) {
                auto vt = at<void*>(work, 0);
                auto arrays = at<void**>(work, 0x18);
                if (arrays && arrays[0] && at<unsigned long>(vt, 0x98) == image_base + 0x29e1190) {
                    const auto size = at<unsigned long>(arrays[0], 0x18);
                    for (unsigned i = 0; i < 21 && 0xb5 + i < size; ++i) {
                        o.pocket_work[i] = query<int>(work, 0x98, 0x100000b5 + i);
                        ++o.pocket_work_count;
                    }
                }
            }
        }
        if (auto items = at<void*>(a, 0xc8)) {
            o.item_flags |= 1;
            if (query<bool>(items, 0xb0, 0)) {
                o.item_flags |= 2;
                o.hand_item = query<unsigned>(items, 0xf0, 0);
                o.hand_kind = query<unsigned>(items, 0xc0, 0);
            }
        }
        read_grabs(id, at<void*>(a, 0x158));
        read_shield_group(id, 2, at<void*>(a, 0x100));
        read_shield_group(id, 3, at<void*>(a, 0x108));
        read_shield_group(id, 4, at<void*>(a, 0x110));
        if (auto ground = at<void*>(a, 0x58)) {
            o.contact = o.terrain_mask;
            if (header.flags & 1) {
                o.cliff_mode_getter = at<unsigned long>(at<void*>(ground, 0), 0x1f0) - image_base;
                o.cliff_check_kind = query<int>(ground, 0x1f0);
                // Snapshot the inputs used by GroundModule.can_entry_cliff. Calling it would update the candidate.
                if (at<unsigned long>(at<void*>(ground, 0), 0x228) == image_base + 0x37d5a0) {
                    if (auto data = at<void*>(ground, 0x28)) {
                        o.cliff_search_sample = 1;
                        o.cliff_search_selector = at<int>(data, 0x510);
                        o.cliff_search_facing = at<float>(data, 0x508);
                        constexpr unsigned offsets[] = {0x4c0, 0x520, 0x530, 0x540};
                        for (unsigned i = 0; i < 4; ++i) {
                            o.cliff_search_xy[2 * i] = at<float>(data, offsets[i]);
                            o.cliff_search_xy[2 * i + 1] = at<float>(data, offsets[i] + 4);
                        }
                    }
                }
            }
            o.ground_state =
                1u | (query<bool>(ground, 0x330) ? 2u : 0u) | (query<bool>(ground, 0x208) ? 4u : 0u);
            if (query<bool>(ground, 0x670))
                o.ground_state |= 8u;
            if (o.ground_state & 4u) {
                const auto p = query<Simd4>(ground, 0x248);
                o.hang_anchor = {p[0], p[1], p[2]};
                o.hang_direction = query<float>(ground, 0x258);
                o.ground_state |= 16u;
            }
            for (unsigned i = 0; i < 4; ++i) {
                const auto pos = query<Simd4>(ground, 0x4f0 + i * 8);
                o.collision_diamond[i][0] = pos[0];
                o.collision_diamond[i][1] = pos[1];
            }
        }
        o.entry = entry_id(id);
        if (o.entry >= 0 && o.entry < 8 && *fighter_manager) {
            if (o.metamon_flags & 2) {
                if (auto entry = fighter_entry(*fighter_manager, o.entry)) {
                    o.metamon_source_item = at<unsigned>(entry, 0x56a0);
                    o.metamon_source_entry = at<int>(entry, 0x56a4);
                    o.metamon_flags |= 8;
                }
            }
            if (auto info = information(*fighter_manager, o.entry)) {
                if (auto stats = at<void*>(info, 8)) {
                    o.stocks = at<int>(stats, 0xc8);
                    // The 1.0.0 charge path compares this entry statistic with 100 before set_final.
                    if ((header.flags & 1) && query<bool>(info, 0x10)) {
                        o.final_gauge = at<float>(stats, 0x184);
                        o.final_bits |= 512u;
                    }
                    o.score_flags = 1 | (at<unsigned char>(stats, 0x183) ? 2u : 0u);
                    o.deaths = dead_count(info, -2);
                    o.self_destructs = suicide_count(info, -2);
                    o.total_beats = beat_count(info, -2);
                    for (unsigned i = 0; i < 8; ++i)
                        o.beat_columns[i] = beat_column(stats, i);
                    for (unsigned i = 0; i < 3; ++i)
                        o.beat_extra[i] = at<int>(stats, 0x12c + i * 4);
                    if (__atomic_load_n(reinterpret_cast<unsigned char*>(image_base + 0x649d630),
                                        __ATOMIC_ACQUIRE) &
                        1) {
                        o.rule_type = *reinterpret_cast<unsigned char*>(image_base + 0x64548d2);
                        o.score_flags |= 4;
                    }
                    auto manager_data = at<void*>(*fighter_manager, 0);
                    if ((header.flags & 1) && manager_data && at<unsigned>(manager_data, 0xa0) <= 8) {
                        o.beat_difference = beat_difference(*fighter_manager, o.entry);
                        o.score_flags |= 8;
                    }
                }
            }
        }
        auto& interaction = o.interaction;
        if (auto capture = at<void*>(a, 0x120)) {
            interaction.flags |= 1;
            if (query<bool>(capture, 0x60))
                interaction.flags |= 2;
            interaction.captured = query<unsigned>(capture, 0xc8);
        }
        if (auto link = at<void*>(a, 0xd0)) {
            interaction.flags |= 4;
            if (query<bool>(link, 0x70, 0)) {
                interaction.flags |= 8;
                interaction.parent = query<unsigned>(link, 0x1a8, 0);
            }
        }
        if (auto d = at<void*>(a, 0xa8)) {
            o.damage = query<float>(d, 0xa8, 0);
            if (header.flags & 1)
                o.reaction_vtable = at<unsigned long>(d, 0) - image_base;
            if (o.reaction_vtable == 0x406aa20 || o.reaction_vtable == 0x405cfb0) {
                o.reaction_flags = 1;
                for (unsigned bit = 0; bit < 3; ++bit)
                    if (at<unsigned char>(d, 0x44 + bit))
                        o.reaction_flags |= 2u << bit;
                o.reaction_global_mode = at<int>(d, 0x20);
                o.reaction_banks[0] = at<Object::ReactionBank>(d, 0x24);
                o.reaction_banks[1] = at<Object::ReactionBank>(d, 0x34);
            }
            // DamageModule.damage_log returns a retained record. Its Lua serializer
            // in this build names every offset here, including both object IDs.
            if (auto log = query<void*>(d, 0x168)) {
                interaction.flags |= 16;
                interaction.source = at<unsigned>(log, 0x80);
                interaction.owner = at<unsigned>(log, 0x84);
                interaction.amount = at<float>(log, 0x58);
                interaction.reaction = at<float>(log, 0);
                interaction.reaction_frames = at<float>(log, 0x48);
                interaction.angle = at<float>(log, 0x40);
                interaction.facing = at<float>(log, 0x44);
                interaction.hitstop = at<int>(log, 0x4c);
                interaction.attack_team = at<int>(log, 0x5c);
                interaction.attribute = at<unsigned long>(log, 0x50);
                interaction.hit_position = at<Vec>(log, 0x20);
                interaction.launch_speed = at<XY>(log, 0x10);
                interaction.attack_speed = at<XY>(log, 0x30);
                for (unsigned i = 0; i < 6; ++i)
                    if (at<unsigned char>(log, 0x89 + i))
                        interaction.log_flags |= 1u << i;
            }
        }
        if (auto c = at<void*>(a, 0x48)) {
            if (header.flags & 1) {
                auto table = at<void*>(c, 0);
                o.command_life_getter = at<unsigned long>(table, 0x358) - image_base;
                o.command_max_getter = at<unsigned long>(table, 0x360) - image_base;
                o.command_life_max = query<int>(c, 0x360);
                for (int i = 0; i < 30; ++i)
                    o.command_life[i] = query<int>(c, 0x358, 0, i);
                o.command_life_valid = 1;
                o.aerial_kind = query<int>(c, 0x3a0);
                o.aerial_kind_valid = 1;
            }
            if ((header.flags & 1) && ((o.status >= 65 && o.status <= 70) || o.status == 99)) {
                // CaptureWaitCommon and DamageSong_Main both read channel zero of the clatter timer.
                o.capture_clatter_time = query<float>(c, 0xa0, 0);
                o.capture_timer_valid = 1;
            }
            o.stick_x = query<float>(c, 0x170);
            o.stick_y = query<float>(c, 0x180);
            o.previous_stick = {query<float>(c, 0x178), query<float>(c, 0x188)};
            o.sub_stick = {query<float>(c, 0x1f8), query<float>(c, 0x208)};
            o.previous_sub_stick = {query<float>(c, 0x200), query<float>(c, 0x210)};
            o.held = query<unsigned>(c, 0x230);
            o.previous_held = query<unsigned>(c, 0x238);
            o.triggered = query<unsigned>(c, 0x218);
            o.released = query<unsigned>(c, 0x240);
            o.pad_flags = query<unsigned>(c, 0x338);
            for (int cat = 0; cat < 4; ++cat)
                o.commands[cat] = query<unsigned>(c, 0x340, cat);
            o.control_valid = 1;
            o.guard_trigger_count = query<unsigned char>(c, 0x220, 3);
            o.guard_trigger_count_prev = query<unsigned char>(c, 0x228, 3);
            o.passive_valid |= 1;
            constexpr int buttons[]{0, 1, 2, 3, 9};
            for (int button : buttons)
                if (query<bool>(c, 0x258, button))
                    o.buttons |= 1u << button;
        }
        if (auto work = at<void*>(a, 0x50)) {
            // Robin's aerial callbacks call these two methods on her own work module.
            // Her fighter-specific module need not use the common fighter vtable below.
            if ((header.flags & 1) && cat == 0 && o.kind == 56) {
                auto table = at<void*>(work, 0);
                if (table && at<void*>(table, 0x108) && at<void*>(table, 0xb0)) {
                    o.robin_sword_on = query<bool>(work, 0x108, 0x200000ca);
                    o.robin_sword_points = query<long>(work, 0xb0, 0x100000bb);
                    o.robin_work_valid = 1;
                }
            }
            if ((header.flags & 1) && cat == 0 && (o.kind == 0x4b || o.kind == 0x4c)) {
                // The two 1.0.0 Popo specializers find the other body by different paths.
                o.partner_work_id = query<unsigned>(work, 0x98, 0x100000b3);
                o.partner_bits = 1;
                if ((o.partner_work_id >> 28) == 0 && active(o.partner_work_id) &&
                    accessor(o.partner_work_id)) {
                    const auto pos = ice_partner_position(a);
                    o.partner_position = {pos[0], pos[1], pos[2]};
                    o.partner_bits |= 2;
                }
                if (at<unsigned char>(object, 0x80)) {
                    o.partner_bits |= 4;
                    auto other = at<void*>(object, 0x78);
                    if (other && at<unsigned char>(other, 0x3a) > 3) {
                        const auto oid = at<unsigned>(other, 8);
                        if ((oid >> 28) == 0 && active(oid) && accessor(oid) == at<void*>(other, 0x20)) {
                            o.partner_motion_id = oid;
                            o.partner_motion = ice_partner_motion(object);
                            o.partner_bits |= 8;
                        }
                    }
                }
            }
            o.timing_flags |= 16;
            o.damage_reaction_frame = query<float>(work, 0x58, 18);
            o.damage_reaction_frame_last = query<float>(work, 0x58, 19);
            auto vt = at<unsigned long>(work, 0);
            if (vt == image_base + 0x406dec8 || vt == image_base + 0x4063270) {
                // GuardDamage init in common writes status integer 0xe via WorkModule.
                if (at<unsigned long>(reinterpret_cast<void*>(vt), 0x98) == image_base + 0x29e1190) {
                    auto arrays = at<void**>(work, 0x18);
                    auto instance = arrays ? arrays[0] : nullptr;
                    auto status_work = arrays ? arrays[1] : nullptr;
                    if ((header.flags & 1) && o.kind == 65 && instance && at<void*>(instance, 0x30) &&
                        at<unsigned long>(instance, 0x28) > 6 &&
                        at<unsigned long>(reinterpret_cast<void*>(vt), 0x108) ==
                            image_base + 0x29e1490) {
                        o.fighter_ink_fields |= 1u | (query<bool>(work, 0x108, 0x200000ce) ? 2u : 0u);
                    }
                    if ((header.flags & 1) && o.kind == 7 &&
                        ((o.status == 54 && o.motion == 0xc3495ada5UL) ||
                         (o.status == 24 && o.motion == 0xd58f78ef7UL)) &&
                        status_work && at<unsigned long>(status_work, 0x28) > 0 &&
                        at<void*>(status_work, 0x30) &&
                        at<unsigned long>(reinterpret_cast<void*>(vt), 0x108) ==
                            image_base + 0x29e1490) {
                        o.attack_air_landing_bits |= 4 | (query<bool>(work, 0x108, 0x2100000f) ? 8 : 0);
                    }
                    if ((header.flags & 1) && o.status >= 45 && o.status <= 53 && status_work) {
                        if (at<void*>(status_work, 0x10) && at<unsigned long>(status_work, 8) > 0) {
                            o.smash_work = query<float>(work, 0x58, 0x01000000);
                            o.smash_flags |= 2;
                        }
                        if (at<void*>(status_work, 0x20) && at<unsigned long>(status_work, 0x18) > 13) {
                            o.smash_loop_remaining = query<int>(work, 0x98, 0x11000008);
                            o.smash_loop_base = query<int>(work, 0x98, 0x1100000c);
                            o.smash_loop_total = query<int>(work, 0x98, 0x1100000d);
                            o.smash_keep = query<int>(work, 0x98, 0x11000009);
                            o.smash_flags |= 4;
                        }
                        if (at<void*>(status_work, 0x30) && at<unsigned long>(status_work, 0x28) > 0) {
                            o.smash_flags |= 8u | (query<bool>(work, 0x108, 0x2100000c) ? 16u : 0u);
                        }
                    }
                    if ((header.flags & 1) && instance && at<void*>(instance, 0x10) &&
                        at<unsigned long>(instance, 8) > 0x2f && at<void*>(instance, 0x20) &&
                        at<unsigned long>(instance, 0x18) > 0x7a) {
                        o.dodge_work_flags = 1;
                        o.dodge_penalty_timer = query<int>(work, 0x98, 0x10000079);
                        o.dodge_recovery_timer = query<int>(work, 0x98, 0x1000007a);
                        // Build 1.0.0 reads the spot-dodge usage float at 0x2c.
                        for (int i = 0; i < 4; ++i)
                            o.dodge_usage[i] = query<float>(work, 0x58, 0x2c + i);
                        if (o.status >= 31 && o.status <= 35 && status_work &&
                            at<void*>(status_work, 0x20) && at<unsigned long>(status_work, 0x18) > 10 &&
                            at<void*>(status_work, 0x10) && at<unsigned long>(status_work, 8) > 9) {
                            o.dodge_work_flags |= 2;
                            o.dodge_frame = query<int>(work, 0x98, 0x11000005);
                            o.dodge_xlu_work = query<int>(work, 0x98, 0x11000009);
                            o.dodge_normal_work = query<int>(work, 0x98, 0x1100000a);
                            o.dodge_rate_work = query<float>(work, 0x58, 0x01000009);
                        }
                    }
                    if ((header.flags & 1) && o.status >= 71 && o.status <= 79 && status_work &&
                        at<void*>(status_work, 0x20) && at<unsigned long>(status_work, 0x18) > 10) {
                        o.attack_disable = query<int>(work, 0x98, 0x11000009);
                        o.escape_disable = query<int>(work, 0x98, 0x1100000a);
                        // The two comparisons in common::sub_DamageFlyChkUniq use damage energy ID 4.
                        o.fly_attack_speed_limit =
                            query<float>(work, 0x240, 0x6e5ec7051UL, 0x17a2c004beUL);
                        o.fly_escape_speed_limit =
                            query<float>(work, 0x240, 0x6e5ec7051UL, 0x17ef84fd46UL);
                        o.fly_options_flags = 1;
                        if (auto kinetic = at<void*>(a, 0x68)) {
                            if (auto energy = query<void*>(kinetic, 0x60, 4)) {
                                if (auto speed = query<XY*>(energy, 0x20)) {
                                    o.damage_energy_speed = *speed;
                                    o.fly_options_flags |= 2;
                                }
                            }
                        }
                        if (at<unsigned long>(reinterpret_cast<void*>(vt), 0x108) ==
                            image_base + 0x29e1490) {
                            o.fly_options_flags |= 4u |
                                                   (query<bool>(work, 0x108, 0x20000017) ? 8u : 0u) |
                                                   (query<bool>(work, 0x108, 0x20000043) ? 16u : 0u);
                        }
                    }
                    if (at<unsigned long>(reinterpret_cast<void*>(vt), 0x108) ==
                        image_base + 0x29e1490) {
                        if (status_work && at<void*>(status_work, 0x30) &&
                            at<unsigned long>(status_work, 0x28) > 0)
                            o.mobility_bits = 1u | (query<bool>(work, 0x108, 0x21000001) ? 2u : 0u) |
                                              (query<bool>(work, 0x108, 0x21000003) ? 4u : 0u);
                        if (instance && at<void*>(instance, 0x30) &&
                            at<unsigned long>(instance, 0x28) > 4)
                            o.mobility_bits |= 8u | (query<bool>(work, 0x108, 0x20000099) ? 16u : 0u);
                    }
                    if (instance && at<void*>(instance, 0x10) && at<unsigned long>(instance, 8) > 0x32 &&
                        at<unsigned long>(reinterpret_cast<void*>(vt), 0x58) == image_base + 0x29e1050) {
                        o.final_add_damage = query<float>(work, 0x58, 0x32);
                        o.final_bits |= 1;
                    }
                    if (instance && at<unsigned long>(instance, 0x18) > 0xab) {
                        o.cliff_no_catch_frames = query<int>(work, 0x98, 0x10000004);
                        o.cliff_count = query<int>(work, 0x98, 0x100000ab);
                        o.cliff_work_flags |= 1;
                    }
                    if ((header.flags & 1) && instance && at<void*>(instance, 0x20) &&
                        at<unsigned long>(instance, 0x18) > 0x51 && at<void*>(instance, 0x30) &&
                        at<unsigned long>(instance, 0x28) > 3) {
                        // Common's cliff-wait calculation and the consuming cliff-XLU gate.
                        o.cliff_air_frames = query<int>(work, 0x98, 0x10000051);
                        o.cliff_hang_multiplier = query<float>(work, 0x240, 0x1b121bcb97UL, 0UL);
                        o.cliff_budget_flags = 1u | (query<bool>(work, 0x108, 0x2000006b) ? 2u : 0u);
                    }
                    if (o.status == 119 && status_work && at<unsigned long>(status_work, 0x18) > 6) {
                        o.cliff_wait_frames = query<int>(work, 0x98, 0x11000006);
                        o.cliff_work_flags |= 2;
                    }
                    if (o.status == 30 && status_work && at<unsigned long>(status_work, 0x18) > 0xe) {
                        o.guard_stiff_frames = query<int>(work, 0x98, 0x1100000e);
                        o.guard_stiff_valid = 1;
                    }
                    if ((o.status == 34 || o.status == 35) && status_work &&
                        at<unsigned long>(status_work, 0x18) > 5) {
                        o.escape_frame = query<int>(work, 0x98, 0x11000005);
                        o.escape_passive_bits = 1u | (query<bool>(work, 0x108, 0x21000010) ? 2u : 0u) |
                                                (query<bool>(work, 0x108, 0x21000011) ? 4u : 0u);
                    }
                }
                o.identity_flags = 1u | (query<bool>(work, 0x108, 0x20000044) ? 2u : 0u);
                o.final_bits |= 2;
                for (int i = 0; i < 5; ++i)
                    if (query<bool>(work, 0x108, 0x20000008 + i))
                        o.final_bits |= 4u << i;
                if ((header.flags & 1) && *fighter_manager && at<void*>(*fighter_manager, 0)) {
                    o.final_actor_entry = final_actor(*fighter_manager);
                    o.final_bits |= 128u | (manager_final(*fighter_manager) ? 256u : 0u);
                }
                // Common's attack_air_common_strans reads this status flag before selecting the landing.
                if (o.status == 54)
                    o.attack_air_landing_bits |= 1 | (query<bool>(work, 0x108, 0x2100000c) ? 2 : 0);
                o.work_entry = query<int>(work, 0x98, 0x10000000);
                if (header.flags & 1) {
                    o.pattern.serial = query<int>(work, 0x98, 0x10000041);
                    o.pattern.flags |= 8;
                }
                if (o.work_entry >= 0 && o.work_entry < 8 && *fighter_manager) {
                    if (auto ent = fighter_entry(*fighter_manager, o.work_entry)) {
                        if ((header.flags & 1) && at<void*>(*fighter_manager, 0)) {
                            o.pattern.mode = at<unsigned char>(at<void*>(*fighter_manager, 0), 0xcf);
                            o.pattern.flags |= 1;
                            auto common = at<void**>((void*)image_base, 0x430aa80);
                            auto alternate = at<void**>((void*)image_base, 0x430aaa8);
                            read_pattern_weights(
                                o.pattern, common && *common ? at<void*>(*common, 0x50) : nullptr,
                                o.pattern.mode == 2 && alternate && *alternate ? at<void*>(*alternate, 0)
                                                                               : nullptr);
                            read_stale_moves(o.pattern, ent, o.kind);
                        }
                        o.entry_current = current_fighter(ent);
                        o.identity_flags |= 4u;
                    }
                }
                // Common fighter IDs from this build's Lua registration.
                o.boundary_flags = 65;
                o.magnifier_applications =
                    __atomic_load_n(&magnifier_counts[id >> 16], __ATOMIC_RELAXED);
                constexpr int boundary_ids[]{0x2000002b, 0x2000002d, 0x2000002e, 0x2000002f, 0x20000050};
                for (unsigned i = 0; i < 5; ++i)
                    if (query<bool>(work, 0x108, boundary_ids[i]))
                        o.boundary_flags |= 2u << i;
                o.loupe_frame = query<int>(work, 0x98, 0x10000038);
                o.dead_reason = query<int>(work, 0x98, 0x10000033);
                o.reserve_dead_area = query<int>(work, 0x98, 0x10000066);
                constexpr unsigned long common = 0x06e5ec7051UL;
                // The common floor-tech check obtains the multiplier from the fighter's parameters.
                o.passive_trigger_frame = query<int>(work, 0x220, common, 0x15ba3cdb02UL);
                o.passive_trigger_frame_mul = query<float>(work, 0x240, 0x1997fb096cUL, 0UL);
                o.no_rapid_frame_value = query<int>(work, 0x220, common, 0x14459066ddUL);
                o.invalid_passive_speed = query<float>(work, 0x240, common, 0x15fc7882a0UL);
                o.escape_passive_frames = query<int>(work, 0x220, common, 0x204c1e14aaUL);
                o.passive_roll_stick = query<float>(work, 0x240, common, 0x1586a6ebc7UL);
                o.passive_valid |= 2u | (query<bool>(work, 0x108, 0x2000006c) ? 4u : 0u);
                o.loupe_interval = query<int>(work, 0x220, common, 0x15b4ffaa59UL);
                o.loupe_damage = query<float>(work, 0x240, common, 0x0c98feca5fUL);
                o.loupe_limit = query<float>(work, 0x240, common, 0x123e6ac678UL);
                auto count = at<unsigned long>(work, 0x20);
                auto terms = at<const unsigned char*>(work, 0x28);
                if (terms && count <= sizeof(o.term_flags)) {
                    o.timing_flags |= 128;
                    o.term_count = static_cast<unsigned>(count);
                    for (unsigned i = 0; i < o.term_count; ++i) {
                        unsigned char bits = terms[i];
                        o.term_flags[i] = bits;
                        bool enabled = !(bits & 0x18) && (bits & ((bits & 2) ? 4 : 1));
                        if (enabled != query<bool>(work, 0x180, int(0x1e000000u + i)))
                            ++o.term_disagreements;
                    }
                }
            }
            o.shield = query<float>(work, 0x58, 5);
            o.shield_max = query<float>(work, 0x58, 7);
            o.jumps_used = query<int>(work, 0x98, 0x10000002);
            o.jumps_max = query<int>(work, 0x98, 0x10000003);
        }
        if (auto cancel = at<void*>(a, 0x128)) {
            o.timing_flags |= 32;
            if (query<bool>(cancel, 0x48))
                o.timing_flags |= 64;
        }
        if (auto h = at<void*>(a, 0xb0)) {
            o.whole_hit_status = query<int>(h, 0xd8, 0);
            int count = query<int>(h, 0x160, 0);
            if (count < 0 || count > 96) {
                header.flags |= 32;
                return;
            }
            // Group zero is the fighter body. Verify the concrete HitModule type
            // before reading its part array, as special fighters may override it.
            if (at<unsigned long>(h, 0) != image_base + 0x406bbd8) {
                header.flags |= 32;
                return;
            }
            const auto groups = at<void*>(h, 0x60);
            const auto parts = at<char*>(h, 0x70);
            if (!groups || !parts) {
                if (count)
                    header.flags |= 32;
                return;
            }
            // Group zero. The two timed setters write +0x24 and +0x28.
            o.hurt_group_flags = 1 | (at<unsigned char>(groups, 0x31) ? 2u : 0u) |
                                 (at<unsigned char>(groups, 0x32) ? 4u : 0u);
            o.total_hit_status = query<int>(h, 0x150, 0);
            o.global_hit_status = query<int>(h, 0x140, 0);
            o.xlu_frames = at<int>(groups, 0x24);
            o.invincible_frames = query<int>(h, 0x138, 0);
            const int first = at<short>(groups, 4);
            if (first < 0) {
                header.flags |= 32;
                return;
            }
            for (int part = 0; part < count; ++part) {
                if (header.hurt_points >= 256) {
                    header.flags |= 32;
                    break;
                }
                auto& point = hurt_points[header.hurt_points++];
                point.owner = id;
                point.part = part;
                point.status = query<int>(h, 0x148, part, 0);
                point.part_status = at<int>(parts, (first + part) * 0x50);
                point.reserved_hurt = 0;
                auto xyz = query<Simd4>(h, 0x1f0, part, 0);
                point.center = {xyz[0], xyz[1], xyz[2]};
                const char* data = parts + (first + part) * 0x50 + 8;
                point.local_a = at<Vec>(data, 0);
                point.local_b = at<Vec>(data, 12);
                point.radius = at<float>(data, 24);
                point.bone = at<unsigned long>(data, 32);
                point.shape = at<unsigned>(data, 52);
                auto primitive = primitive_for(at<char*>(h, 0x28), at<int>(groups, 0), part);
                point.native_valid =
                    read_shape(primitive, point.native_a, point.native_b, point.native_radius);
                point.input = shape_input(primitive);
                point.world_a = joint_position(id, point.bone, point.local_a);
                point.world_b = point.world_a;
                if (point.shape == 2)
                    point.world_b = joint_position(id, point.bone, point.local_b);
            }
        }
    }
}
void read_stage_lines() {
    // Walk the same two sentinel lists and 32 layers as ground::ray_check_for_ground_trace.
    // Consume live pointers during this callback only, since stage objects can be removed.
    auto manager = *ground_manager;
    if (!manager || at<int>(manager, 0x2f4) != 1) {
        header.flags |= 64;
        return;
    }
    unsigned mask = at<unsigned>(manager, 0x134) & at<unsigned>(manager, 0x138);
    for (unsigned layer = 0; layer < 32; ++layer) {
        if (!(mask & (1u << layer)))
            continue;
        auto tree = at<char*>(manager, 0x30 + 8 * layer);
        if (!tree) {
            header.flags |= 64;
            continue;
        }
        const char* end_group = tree + 8;
        auto group = at<const char*>(end_group, 0);
        for (unsigned g = 0; group != end_group; ++g, group = at<const char*>(group, 0)) {
            if (!group || g >= 1024) {
                header.flags |= 64;
                break;
            }
            if (!at<unsigned char>(group, 0xe0) || at<unsigned char>(group, 0xe8))
                continue;
            const char* end_line = group + 0x80;
            auto line = at<const char*>(end_line, 0);
            for (unsigned i = 0; line != end_line; ++i, line = at<const char*>(line, 0)) {
                if (!line || i >= 4096) {
                    header.flags |= 64;
                    break;
                }
                if (!at<unsigned char>(line, 0xf8))
                    continue;
                auto a = at<char*>(line, 0x88), b = at<char*>(line, 0x90);
                if (!a || !b) {
                    header.flags |= 64;
                    continue;
                }
                if (header.lines >= 512) {
                    header.flags |= 64;
                    return;
                }
                auto& out = lines[header.lines++];
                unsigned attr =
                    at<unsigned char>(line, 0xc5) | (unsigned(at<unsigned char>(line, 0xc6)) << 8);
                out = {layer,
                       g,
                       i,
                       attr,
                       at<XY>(a, 0x10),
                       at<XY>(b, 0x10),
                       at<XY>(line, 0xa0),
                       reinterpret_cast<unsigned long>(line),
                       at<int>(line, 0xd0),
                       0};
            }
        }
    }
}
void collect(bool collision, unsigned long sequence) {
    nn::fs::DirectoryEntryType type;
    bool armed = !nn::fs::GetEntryType(&type, collision ? collision_enabled : enabled);
    if (collision && !armed)
        return;
    SamplingLock guard;
    unsigned hits = 0;
    bool overflow = false;
    if (!collision) {
        lock_hits();
        hits = pending_count;
        overflow = pending_overflow;
        for (unsigned i = 0; i < hits; ++i)
            frame_hits[i] = pending_hits[i];
        pending_count = 0;
        pending_overflow = false;
        __atomic_clear(&hit_lock, __ATOMIC_RELEASE);
    }
    unsigned pairs = 0;
    unsigned filters = 0;
    bool filter_loss = false;
    bool pair_loss = false;
    bool tracing = false;
    if (!collision) {
        tracing = __atomic_load_n(&pairs_enabled, __ATOMIC_RELAXED);
        __atomic_store_n(&pairs_enabled, armed && !nn::fs::GetEntryType(&type, pairs_marker),
                         __ATOMIC_RELEASE);
        while (__atomic_test_and_set(&pairs_lock, __ATOMIC_ACQUIRE)) {
        }
        pairs = pending_pair_count;
        pair_loss = pairs_overflow;
        for (unsigned i = 0; i < pairs; ++i)
            frame_pairs[i] = pending_pairs[i];
        pending_pair_count = 0;
        pairs_overflow = false;
        filters = pending_filter_count;
        filter_loss = filter_overflow;
        for (unsigned i = 0; i < filters; ++i)
            frame_filters[i] = pending_filters[i];
        pending_filter_count = 0;
        filter_overflow = false;
        __atomic_clear(&pairs_lock, __ATOMIC_RELEASE);
    }
    unsigned queries = 0;
    bool query_traced = false, query_loss = false;
    if (!collision && original_term) {
        query_traced = __atomic_load_n(&query_armed, __ATOMIC_ACQUIRE);
        __atomic_store_n(&query_armed, armed && __atomic_load_n(&common_base, __ATOMIC_ACQUIRE),
                         __ATOMIC_RELEASE);
        while (__atomic_test_and_set(&query_lock, __ATOMIC_ACQUIRE)) {
        }
        queries = query_count;
        query_loss = query_overflow;
        for (unsigned i = 0; i < queries; ++i)
            frame_queries[i] = pending_queries[i];
        query_count = 0;
        query_overflow = false;
        __atomic_clear(&query_lock, __ATOMIC_RELEASE);
    }
    const bool ready = armed && ready_go();
    unsigned mutations = 0, mutation_flags = 0;
    {
        while (__atomic_test_and_set(&slot_lock, __ATOMIC_ACQUIRE)) {
        }
        const auto epoch = __atomic_load_n(&slot_epoch, __ATOMIC_RELAXED);
        mutation_flags = epoch & 1u;
        if (slot_overflow)
            mutation_flags |= 2;
        mutations = pending_slot_count;
        for (unsigned i = 0; i < mutations; ++i)
            published_slots[i] = pending_slots[i];
        // The collision snapshot sees only commits already enqueued. Keep the full
        // interval intact for existing fighter-end consumers and later collision passes.
        if (!collision) {
            pending_slot_count = 0;
            slot_overflow = false;
            if (bool(epoch & 1u) != ready)
                __atomic_store_n(&slot_epoch, epoch + 1, __ATOMIC_RELEASE);
        }
        __atomic_clear(&slot_lock, __ATOMIC_RELEASE);
    }
    drain_cliff_queries(ready);
    header = {0x50414d46, 121, 0, ready ? 1u : 0u, session, sequence, remaining(), 0, 0, 0};
    drain_status_writes(ready);
    if (!armed)
        return;
    header.mutation_count = mutations;
    header.mutation_flags = mutation_flags;
    object_hurt_count = 0;
    header.queries = queries;
    header.queries_enabled = query_traced;
    if (query_loss)
        header.flags |= 1024;
    header.pairs = pairs;
    header.pairs_enabled = tracing;
    header.filter_count = filters;
    header.filter_flags = unsigned(tracing) | (unsigned(filter_loss) << 1);
    if (pair_loss)
        header.flags |= 512;
    header.sample_phase = collision ? 1u : 0u;
    header.fighter_ends = __atomic_load_n(&frame, __ATOMIC_RELAXED);
    header.object_begins = __atomic_load_n(&begin_count, __ATOMIC_RELAXED);
    header.collision_passes = __atomic_load_n(&collision_count, __ATOMIC_RELAXED);
    if (auto slow = *battle_slow) {
        header.slow_phase = at<unsigned>(slow, 0);
        header.slow_rate = at<float>(slow, 4);
    }
    header.notifications = hits;
    if (overflow)
        header.flags |= 256;
    header.stage = stage_id();
    auto blast = blast_zone(), view = view_range();
    for (int i = 0; i < 4; ++i) {
        header.blast[i] = blast[i];
        header.view[i] = view[i];
    }
    read_camera(ready);
    // Same five indexed tables and strides used by this build's battle-object lookup.
    if (auto tables = *category_tables)
        for (unsigned cat = 0; cat < 5; cat++) {
            auto table = tables[cat];
            if (!table)
                continue;
            auto data = at<char*>(table, 8);
            unsigned count = at<unsigned>(table, 0x18);
            if (!data || count > 4096) {
                header.flags |= 16;
                continue;
            }
            for (unsigned slot = 0; slot < count; ++slot) {
                auto obj = data + slot * object_strides[cat];
                if ((at<unsigned>(obj, 8) >> 16) == ((cat << 12) | slot))
                    read_object(obj);
            }
        }
    const unsigned os = header.objects * sizeof(Object), bs = header.boxes * sizeof(Hitbox);
    if (collision && contact_trace_enabled)
        record_contact_history();
    const unsigned hs = header.hurt_points * sizeof(HurtPoint);
    if (header.flags & 1)
        read_stage_lines();
    const unsigned ls = header.lines * sizeof(StageLine);
    const unsigned vs = header.volumes * sizeof(Volume);
    const unsigned ns = hits * sizeof(HitNotification);
    const unsigned ps = pairs * sizeof(PairTest);
    const unsigned qs = queries * sizeof(TermQuery);
    if ((header.flags & 1) && !nn::fs::GetEntryType(&type, "sd:/libultimate/joint-poses.on")) {
        header.joint_flags = 1;
        sample_model_joints();
    }
    const unsigned js = header.joint_count * sizeof(JointQuery);
    const unsigned ohs = object_hurt_count * sizeof(HurtPoint);
    header.hurt_points += object_hurt_count;
    const unsigned ms = mutations * sizeof(SlotMutation);
    const unsigned ws = header.writes * sizeof(StatusWrite), wbs = header.write_boxes * sizeof(WriteBox);
    const unsigned fs = filters * sizeof(FilterCheck);
    const unsigned cs = cliff_header[0] * sizeof(CliffQuery);
    const auto scoreboard = read_entry_scoreboard(ready);
    header.bytes = sizeof(Header) + sizeof(cliff_header) + sizeof(CameraSample) + sizeof(scoreboard) +
                   os + bs + hs + ohs + ls + vs + ns + qs + ps + js + ms + ws + wbs + fs + cs + 8;
    const unsigned long trailer = ~sequence;
    const JournalPart parts[] = {{&header, sizeof(header)},
                                 {cliff_header, sizeof(cliff_header)},
                                 {&camera_sample, sizeof(CameraSample)},
                                 {&scoreboard, sizeof(scoreboard)},
                                 {objects, os},
                                 {boxes, bs},
                                 {hurt_points, hs},
                                 {object_hurt_points, ohs},
                                 {lines, ls},
                                 {volumes, vs},
                                 {frame_hits, ns},
                                 {frame_queries, qs},
                                 {frame_pairs, ps},
                                 {joint_queries, js},
                                 {published_slots, ms},
                                 {published_writes, ws},
                                 {published_write_boxes, wbs},
                                 {frame_filters, fs},
                                 {cliff_published, cs},
                                 {&trailer, sizeof(trailer)}};
    (collision ? collision_journal : journal).append(parts, sizeof(parts) / sizeof(parts[0]));
}
unsigned long on_frame(void* self) {
    auto ret = original(self);
    collect(false, __atomic_add_fetch(&frame, 1UL, __ATOMIC_RELAXED));
    return ret;
}
unsigned long on_collision(void* self) {
    auto ret = original_collision(self);
    collect(true, __atomic_add_fetch(&collision_count, 1UL, __ATOMIC_RELAXED));
    return ret;
}
} // namespace
extern "C" void plugin_main() asm("main");
extern "C" void plugin_main() {
    unsigned long symbol = 0;
    if (nn::ro::LookupSymbol(&symbol, "_ZN3app14sv_information27get_remaining_time_as_frameEv"))
        return;
    unsigned long base = symbol - 0x18797d0;
    image_base = base;
    const unsigned char expected[] = {0xfd, 0x47, 0x1e, 0xb4, 0x58, 0xc9, 0x15, 0xe7,
                                      0xcd, 0x13, 0xbb, 0xb6, 0x74, 0x20, 0x63, 0x2d};
    for (unsigned i = 0; i < sizeof(expected); ++i)
        if (at<unsigned char>((void*)base, 0x4014db8 + i) != expected[i])
            return;
    category_tables = reinterpret_cast<void***>(base + 0x4319810);
    nn::fs::DirectoryEntryType marker_type;
    session = tick();
    const bool continuous = !nn::fs::GetEntryType(&marker_type, continuous_marker);
    if (continuous)
        nn::fs::CreateFile(current_run_file, 0);
    const bool publish_run = continuous || !nn::fs::GetEntryType(&marker_type, current_run_file);
    if (publish_run && !write_run_reference(session, false))
        return;
    if (continuous && !reserve_run_directory(session))
        return;
    contact_trace_enabled = !nn::fs::GetEntryType(&marker_type, "sd:/libultimate/contact-history.on");
    bool trace_absolute = !nn::fs::GetEntryType(&marker_type, "sd:/libultimate/absolute-calls.on");
    if (!journal.create() || !collision_journal.create())
        return;
    if (contact_trace_enabled && !contact_journal.create()) {
        if (continuous)
            return;
        contact_trace_enabled = false;
    }
    if (trace_absolute && !absolute_journal.create()) {
        if (continuous)
            return;
        trace_absolute = false;
    }
    unsigned long add_load = 0, add_unload = 0;
    if (!nn::ro::LookupSymbol(&add_load, "add_nro_load_hook") &&
        !nn::ro::LookupSymbol(&add_unload, "add_nro_unload_hook")) {
        reinterpret_cast<void (*)(ModuleCallback)>(add_load)(common_loaded);
        reinterpret_cast<void (*)(ModuleCallback)>(add_unload)(common_unloaded);
        if (!nn::fs::GetEntryType(&marker_type, "sd:/libultimate/transition-queries.on"))
            A64HookFunction(reinterpret_cast<void*>(base + 0x29e1840),
                            reinterpret_cast<void*>(observe_term),
                            reinterpret_cast<void**>(&original_term));
    }
    ground_manager = reinterpret_cast<void**>(base + 0x4319c68);
    if (nn::ro::LookupSymbol(&symbol, "_ZN3lib9SingletonIN3app14FighterManagerEE9instance_E"))
        return;
    fighter_manager = reinterpret_cast<void**>(symbol);
    if (nn::ro::LookupSymbol(&symbol, "_ZN3lib9SingletonIN3app16BattleObjectSlowEE9instance_E"))
        return;
    battle_slow = reinterpret_cast<void**>(symbol);
    if (nn::ro::LookupSymbol(&symbol, "_ZN3app14FighterManager30notify_log_event_collision_hitEjjfib"))
        return;
    A64HookFunction(reinterpret_cast<void*>(symbol), reinterpret_cast<void*>(notify_hit),
                    reinterpret_cast<void**>(&original_hit));
    A64InlineHook(reinterpret_cast<void*>(base + 0x4d6a5c),
                  reinterpret_cast<void*>(after_magnifier_damage));
    A64InlineHook(reinterpret_cast<void*>(base + 0x3eafb4),
                  reinterpret_cast<void*>(status_primary_write));
    A64InlineHook(reinterpret_cast<void*>(base + 0x3eaddc), reinterpret_cast<void*>(status_exit_sample));
    A64InlineHook(reinterpret_cast<void*>(base + 0x3eb04c),
                  reinterpret_cast<void*>(status_redirect_write));
    if (trace_absolute) {
        A64HookFunction(reinterpret_cast<void*>(base + 0x341820),
                        reinterpret_cast<void*>(observe_absolute),
                        reinterpret_cast<void**>(&original_absolute));
    }
    A64HookFunction(reinterpret_cast<void*>(base + 0x413440),
                    reinterpret_cast<void*>(observe_shape_test),
                    reinterpret_cast<void**>(&original_shape_test));
    A64InlineHook(reinterpret_cast<void*>(base + 0x34a5d8), reinterpret_cast<void*>(after_shape_filter));
    A64HookFunction(reinterpret_cast<void*>(base + 0x341270), reinterpret_cast<void*>(commit_slot),
                    reinterpret_cast<void**>(&original_commit_slot));
    A64HookFunction(reinterpret_cast<void*>(base + 0x346240),
                    reinterpret_cast<void*>(observe_charge_blend),
                    reinterpret_cast<void**>(&original_blend));
    A64HookFunction(reinterpret_cast<void*>(base + 0x340c00), reinterpret_cast<void*>(clear_slot),
                    reinterpret_cast<void**>(&original_clear_slot));
    A64InlineHook(reinterpret_cast<void*>(base + 0x4137b0), reinterpret_cast<void*>(sphere_first));
    A64InlineHook(reinterpret_cast<void*>(base + 0x4137dc), reinterpret_cast<void*>(sphere_second));
    A64InlineHook(reinterpret_cast<void*>(base + 0x414d9c), reinterpret_cast<void*>(mixed_radii));
    A64InlineHook(reinterpret_cast<void*>(base + 0x413b88), reinterpret_cast<void*>(capsule_second));
    A64InlineHook(reinterpret_cast<void*>(base + 0x413bb4), reinterpret_cast<void*>(capsule_first));
    A64InlineHook(reinterpret_cast<void*>(base + 0x423ae0), reinterpret_cast<void*>(cliff_ranked));
    A64InlineHook(reinterpret_cast<void*>(base + 0x423d58), reinterpret_cast<void*>(cliff_returned));
    install_command_reads(base);
    A64HookFunction(reinterpret_cast<void*>(base + 0x3205a0), reinterpret_cast<void*>(on_begin),
                    reinterpret_cast<void**>(&original_begin));
    A64HookFunction(reinterpret_cast<void*>(base + 0x321660), reinterpret_cast<void*>(on_collision),
                    reinterpret_cast<void**>(&original_collision));
    A64HookFunction(reinterpret_cast<void*>(base + 0x52dea0), reinterpret_cast<void*>(on_frame),
                    reinterpret_cast<void**>(&original));
    nn::fs::CreateFile("sd:/libultimate/frame-map.registered", 0);
    if (run_directory[0]) {
        JournalFile registered{"sd:/libultimate/frame-map.registered", 0};
        if (!registered.create())
            return;
    }
    if (publish_run)
        write_run_reference(session, true);
}
