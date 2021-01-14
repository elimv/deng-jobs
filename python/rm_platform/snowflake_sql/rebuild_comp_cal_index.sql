drop table rm_platform.competitive_calendars_bak;
alter table rm_platform.competitive_calendars rename to competitive_calendars_bak;
commit;
alter table staging.stg_competitive_calendars set schema rm_platform;
commit;
alter table rm_platform.stg_competitive_calendars rename to competitive_calendars;
commit;
create table staging.stg_competitive_calendars as (select * from staging.competitive_calendars where 1=0) ;
commit;

drop table rm_platform.competitive_calendars_city_1;
create table rm_platform.competitive_calendars_city_1 as (select * from rm_platform.competitive_calendars where city_id = 1);
commit;
create index idx_cc_c_1_ucid_unit on rm_platform.competitive_calendars_city_1 (sonder_ucid, unit_id) ;
create index idx_cc_c_1_target_unit on rm_platform.competitive_calendars_city_1 (target_date, unit_id);
commit;

drop table rm_platform.competitive_calendars_city_2;
create table rm_platform.competitive_calendars_city_2 as (select * from rm_platform.competitive_calendars where city_id = 2);
commit;
create index idx_cc_c_2_ucid_unit on rm_platform.competitive_calendars_city_2 (sonder_ucid, unit_id) ;
create index idx_cc_c_2_target_unit on rm_platform.competitive_calendars_city_2 (target_date, unit_id);
commit;

drop table rm_platform.competitive_calendars_city_3;
create table rm_platform.competitive_calendars_city_3 as (select * from rm_platform.competitive_calendars where city_id = 3);
commit;
create index idx_cc_c_3_ucid_unit on rm_platform.competitive_calendars_city_3 (sonder_ucid, unit_id) ;
create index idx_cc_c_3_target_unit on rm_platform.competitive_calendars_city_3 (target_date, unit_id);
commit;

drop table rm_platform.competitive_calendars_city_4;
create table rm_platform.competitive_calendars_city_4 as (select * from rm_platform.competitive_calendars where city_id = 4);
commit;
create index idx_cc_c_4_ucid_unit on rm_platform.competitive_calendars_city_4 (sonder_ucid, unit_id) ;
create index idx_cc_c_4_target_unit on rm_platform.competitive_calendars_city_4 (target_date, unit_id);
commit;

drop table rm_platform.competitive_calendars_city_5;
create table rm_platform.competitive_calendars_city_5 as (select * from rm_platform.competitive_calendars where city_id = 5);
commit;
create index idx_cc_c_5_ucid_unit on rm_platform.competitive_calendars_city_5 (sonder_ucid, unit_id) ;
create index idx_cc_c_5_target_unit on rm_platform.competitive_calendars_city_5 (target_date, unit_id);
commit;

drop table rm_platform.competitive_calendars_city_6;
create table rm_platform.competitive_calendars_city_6 as (select * from rm_platform.competitive_calendars where city_id = 6);
commit;
create index idx_cc_c_6_ucid_unit on rm_platform.competitive_calendars_city_6 (sonder_ucid, unit_id) ;
create index idx_cc_c_6_target_unit on rm_platform.competitive_calendars_city_6 (target_date, unit_id);
commit;

drop table rm_platform.competitive_calendars_city_7;
create table rm_platform.competitive_calendars_city_7 as (select * from rm_platform.competitive_calendars where city_id = 7);
commit;
create index idx_cc_c_7_ucid_unit on rm_platform.competitive_calendars_city_7 (sonder_ucid, unit_id) ;
create index idx_cc_c_7_target_unit on rm_platform.competitive_calendars_city_7 (target_date, unit_id);
commit;

drop table rm_platform.competitive_calendars_city_8;
create table rm_platform.competitive_calendars_city_8 as (select * from rm_platform.competitive_calendars where city_id = 8);
commit;
create index idx_cc_c_8_ucid_unit on rm_platform.competitive_calendars_city_8 (sonder_ucid, unit_id) ;
create index idx_cc_c_8_target_unit on rm_platform.competitive_calendars_city_8 (target_date, unit_id);
commit;

drop table rm_platform.competitive_calendars_city_9;
create table rm_platform.competitive_calendars_city_9 as (select * from rm_platform.competitive_calendars where city_id = 9);
commit;
create index idx_cc_c_9_ucid_unit on rm_platform.competitive_calendars_city_9 (sonder_ucid, unit_id) ;
create index idx_cc_c_9_target_unit on rm_platform.competitive_calendars_city_9 (target_date, unit_id);
commit;

drop table rm_platform.competitive_calendars_city_10;
create table rm_platform.competitive_calendars_city_10 as (select * from rm_platform.competitive_calendars where city_id = 10);
commit;
create index idx_cc_c_10_ucid_unit on rm_platform.competitive_calendars_city_10 (sonder_ucid, unit_id) ;
create index idx_cc_c_10_target_unit on rm_platform.competitive_calendars_city_10 (target_date, unit_id);
commit;

drop table rm_platform.competitive_calendars_city_11;
create table rm_platform.competitive_calendars_city_11 as (select * from rm_platform.competitive_calendars where city_id = 11);
commit;
create index idx_cc_c_11_ucid_unit on rm_platform.competitive_calendars_city_11 (sonder_ucid, unit_id) ;
create index idx_cc_c_11_target_unit on rm_platform.competitive_calendars_city_11 (target_date, unit_id);
commit;

drop table rm_platform.competitive_calendars_city_12;
create table rm_platform.competitive_calendars_city_12 as (select * from rm_platform.competitive_calendars where city_id = 12);
commit;
create index idx_cc_c_12_ucid_unit on rm_platform.competitive_calendars_city_12 (sonder_ucid, unit_id) ;
create index idx_cc_c_12_target_unit on rm_platform.competitive_calendars_city_12 (target_date, unit_id);
commit;

drop table rm_platform.competitive_calendars_city_13;
create table rm_platform.competitive_calendars_city_13 as (select * from rm_platform.competitive_calendars where city_id = 13);
commit;
create index idx_cc_c_13_ucid_unit on rm_platform.competitive_calendars_city_13 (sonder_ucid, unit_id) ;
create index idx_cc_c_13_target_unit on rm_platform.competitive_calendars_city_13 (target_date, unit_id);
commit;

drop table rm_platform.competitive_calendars_city_14;
create table rm_platform.competitive_calendars_city_14 as (select * from rm_platform.competitive_calendars where city_id = 14);
commit;
create index idx_cc_c_14_ucid_unit on rm_platform.competitive_calendars_city_14 (sonder_ucid, unit_id) ;
create index idx_cc_c_14_target_unit on rm_platform.competitive_calendars_city_14 (target_date, unit_id);
commit;

drop table rm_platform.competitive_calendars_city_16;
create table rm_platform.competitive_calendars_city_16 as (select * from rm_platform.competitive_calendars where city_id = 16);
commit;
create index idx_cc_c_16_ucid_unit on rm_platform.competitive_calendars_city_16 (sonder_ucid, unit_id) ;
create index idx_cc_c_16_target_unit on rm_platform.competitive_calendars_city_16 (target_date, unit_id);
commit;

drop table rm_platform.competitive_calendars_city_17;
create table rm_platform.competitive_calendars_city_17 as (select * from rm_platform.competitive_calendars where city_id = 17);
commit;
create index idx_cc_c_17_ucid_unit on rm_platform.competitive_calendars_city_17 (sonder_ucid, unit_id) ;
create index idx_cc_c_17_target_unit on rm_platform.competitive_calendars_city_17 (target_date, unit_id);
commit;

drop table rm_platform.competitive_calendars_city_18;
create table rm_platform.competitive_calendars_city_18 as (select * from rm_platform.competitive_calendars where city_id = 18);
commit;
create index idx_cc_c_18_ucid_unit on rm_platform.competitive_calendars_city_18 (sonder_ucid, unit_id) ;
create index idx_cc_c_18_target_unit on rm_platform.competitive_calendars_city_18 (target_date, unit_id);
commit;

drop table rm_platform.competitive_calendars_city_19;
create table rm_platform.competitive_calendars_city_19 as (select * from rm_platform.competitive_calendars where city_id = 19);
commit;
create index idx_cc_c_19_ucid_unit on rm_platform.competitive_calendars_city_19 (sonder_ucid, unit_id) ;
create index idx_cc_c_19_target_unit on rm_platform.competitive_calendars_city_19 (target_date, unit_id);
commit;

drop table rm_platform.competitive_calendars_city_20;
create table rm_platform.competitive_calendars_city_20 as (select * from rm_platform.competitive_calendars where city_id = 20);
commit;
create index idx_cc_c_20_ucid_unit on rm_platform.competitive_calendars_city_20 (sonder_ucid, unit_id) ;
create index idx_cc_c_20_target_unit on rm_platform.competitive_calendars_city_20 (target_date, unit_id);
commit;

drop table rm_platform.competitive_calendars_city_21;
create table rm_platform.competitive_calendars_city_21 as (select * from rm_platform.competitive_calendars where city_id = 21);
commit;
create index idx_cc_c_21_ucid_unit on rm_platform.competitive_calendars_city_21 (sonder_ucid, unit_id) ;
create index idx_cc_c_21_target_unit on rm_platform.competitive_calendars_city_21 (target_date, unit_id);
commit;

drop table rm_platform.competitive_calendars_city_22;
create table rm_platform.competitive_calendars_city_22 as (select * from rm_platform.competitive_calendars where city_id = 22);
commit;
create index idx_cc_c_22_ucid_unit on rm_platform.competitive_calendars_city_22 (sonder_ucid, unit_id) ;
create index idx_cc_c_22_target_unit on rm_platform.competitive_calendars_city_22 (target_date, unit_id);
commit;

drop table rm_platform.competitive_calendars_city_23;
create table rm_platform.competitive_calendars_city_23 as (select * from rm_platform.competitive_calendars where city_id = 23);
commit;
create index idx_cc_c_23_ucid_unit on rm_platform.competitive_calendars_city_23 (sonder_ucid, unit_id) ;
create index idx_cc_c_23_target_unit on rm_platform.competitive_calendars_city_23 (target_date, unit_id);
commit;

drop table rm_platform.competitive_calendars_city_24;
create table rm_platform.competitive_calendars_city_24 as (select * from rm_platform.competitive_calendars where city_id = 24);
commit;
create index idx_cc_c_24_ucid_unit on rm_platform.competitive_calendars_city_24 (sonder_ucid, unit_id) ;
create index idx_cc_c_24_target_unit on rm_platform.competitive_calendars_city_24 (target_date, unit_id);
commit;

drop table rm_platform.competitive_calendars_city_25;
create table rm_platform.competitive_calendars_city_25 as (select * from rm_platform.competitive_calendars where city_id = 25);
commit;
create index idx_cc_c_25_ucid_unit on rm_platform.competitive_calendars_city_25 (sonder_ucid, unit_id) ;
create index idx_cc_c_25_target_unit on rm_platform.competitive_calendars_city_25 (target_date, unit_id);
commit;

drop table rm_platform.competitive_calendars_city_26;
create table rm_platform.competitive_calendars_city_26 as (select * from rm_platform.competitive_calendars where city_id = 26);
commit;
create index idx_cc_c_26_ucid_unit on rm_platform.competitive_calendars_city_26 (sonder_ucid, unit_id) ;
create index idx_cc_c_26_target_unit on rm_platform.competitive_calendars_city_26 (target_date, unit_id);
commit;

drop table rm_platform.competitive_calendars_city_27;
create table rm_platform.competitive_calendars_city_27 as (select * from rm_platform.competitive_calendars where city_id = 27);
commit;
create index idx_cc_c_27_ucid_unit on rm_platform.competitive_calendars_city_27 (sonder_ucid, unit_id) ;
create index idx_cc_c_27_target_unit on rm_platform.competitive_calendars_city_27 (target_date, unit_id);
commit;

drop table rm_platform.competitive_calendars_city_28;
create table rm_platform.competitive_calendars_city_28 as (select * from rm_platform.competitive_calendars where city_id = 28);
commit;
create index idx_cc_c_28_ucid_unit on rm_platform.competitive_calendars_city_28 (sonder_ucid, unit_id) ;
create index idx_cc_c_28_target_unit on rm_platform.competitive_calendars_city_28 (target_date, unit_id);
commit;

drop table rm_platform.competitive_calendars_city_29;
create table rm_platform.competitive_calendars_city_29 as (select * from rm_platform.competitive_calendars where city_id = 29);
commit;
create index idx_cc_c_29_ucid_unit on rm_platform.competitive_calendars_city_29 (sonder_ucid, unit_id) ;
create index idx_cc_c_29_target_unit on rm_platform.competitive_calendars_city_29 (target_date, unit_id);
commit;

drop table rm_platform.competitive_calendars_city_30;
create table rm_platform.competitive_calendars_city_30 as (select * from rm_platform.competitive_calendars where city_id = 30);
commit;
create index idx_cc_c_30_ucid_unit on rm_platform.competitive_calendars_city_30 (sonder_ucid, unit_id) ;
create index idx_cc_c_30_target_unit on rm_platform.competitive_calendars_city_30 (target_date, unit_id);
commit;

drop table rm_platform.competitive_calendars_city_31;
create table rm_platform.competitive_calendars_city_31 as (select * from rm_platform.competitive_calendars where city_id = 31);
commit;
create index idx_cc_c_31_ucid_unit on rm_platform.competitive_calendars_city_31 (sonder_ucid, unit_id) ;
create index idx_cc_c_31_target_unit on rm_platform.competitive_calendars_city_31 (target_date, unit_id);
commit;

drop table rm_platform.competitive_calendars_city_32;
create table rm_platform.competitive_calendars_city_32 as (select * from rm_platform.competitive_calendars where city_id = 32);
commit;
create index idx_cc_c_32_ucid_unit on rm_platform.competitive_calendars_city_32 (sonder_ucid, unit_id) ;
create index idx_cc_c_32_target_unit on rm_platform.competitive_calendars_city_32 (target_date, unit_id);
commit;

drop table rm_platform.competitive_calendars_city_33;
create table rm_platform.competitive_calendars_city_33 as (select * from rm_platform.competitive_calendars where city_id = 33);
commit;
create index idx_cc_c_33_ucid_unit on rm_platform.competitive_calendars_city_33 (sonder_ucid, unit_id) ;
create index idx_cc_c_33_target_unit on rm_platform.competitive_calendars_city_33 (target_date, unit_id);
commit;

drop table rm_platform.competitive_calendars_city_34;
create table rm_platform.competitive_calendars_city_34 as (select * from rm_platform.competitive_calendars where city_id = 34);
commit;
create index idx_cc_c_34_ucid_unit on rm_platform.competitive_calendars_city_34 (sonder_ucid, unit_id) ;
create index idx_cc_c_34_target_unit on rm_platform.competitive_calendars_city_34 (target_date, unit_id);
commit;

drop table rm_platform.competitive_calendars_city_35;
create table rm_platform.competitive_calendars_city_35 as (select * from rm_platform.competitive_calendars where city_id = 35);
commit;
create index idx_cc_c_35_ucid_unit on rm_platform.competitive_calendars_city_35 (sonder_ucid, unit_id) ;
create index idx_cc_c_35_target_unit on rm_platform.competitive_calendars_city_35 (target_date, unit_id);
commit;

drop table rm_platform.competitive_calendars_city_36;
create table rm_platform.competitive_calendars_city_36 as (select * from rm_platform.competitive_calendars where city_id = 36);
commit;
create index idx_cc_c_36_ucid_unit on rm_platform.competitive_calendars_city_36 (sonder_ucid, unit_id) ;
create index idx_cc_c_36_target_unit on rm_platform.competitive_calendars_city_36 (target_date, unit_id);
commit;

drop table rm_platform.competitive_calendars_city_37;
create table rm_platform.competitive_calendars_city_37 as (select * from rm_platform.competitive_calendars where city_id = 37);
commit;
create index idx_cc_c_37_ucid_unit on rm_platform.competitive_calendars_city_37 (sonder_ucid, unit_id) ;
create index idx_cc_c_37_target_unit on rm_platform.competitive_calendars_city_37 (target_date, unit_id);
commit;

drop table rm_platform.competitive_calendars_city_38;
create table rm_platform.competitive_calendars_city_38 as (select * from rm_platform.competitive_calendars where city_id = 38);
commit;
create index idx_cc_c_38_ucid_unit on rm_platform.competitive_calendars_city_38 (sonder_ucid, unit_id) ;
create index idx_cc_c_38_target_unit on rm_platform.competitive_calendars_city_38 (target_date, unit_id);
commit;

drop table rm_platform.competitive_calendars_city_39;
create table rm_platform.competitive_calendars_city_39 as (select * from rm_platform.competitive_calendars where city_id = 39);
commit;
create index idx_cc_c_39_ucid_unit on rm_platform.competitive_calendars_city_39 (sonder_ucid, unit_id) ;
create index idx_cc_c_39_target_unit on rm_platform.competitive_calendars_city_39 (target_date, unit_id);
commit;

drop table rm_platform.competitive_calendars_city_40;
create table rm_platform.competitive_calendars_city_40 as (select * from rm_platform.competitive_calendars where city_id = 40);
commit;
create index idx_cc_c_40_ucid_unit on rm_platform.competitive_calendars_city_40 (sonder_ucid, unit_id) ;
create index idx_cc_c_40_target_unit on rm_platform.competitive_calendars_city_40 (target_date, unit_id);
commit;

drop table rm_platform.competitive_calendars_city_41;
create table rm_platform.competitive_calendars_city_41 as (select * from rm_platform.competitive_calendars where city_id = 41);
commit;
create index idx_cc_c_41_ucid_unit on rm_platform.competitive_calendars_city_41 (sonder_ucid, unit_id) ;
create index idx_cc_c_41_target_unit on rm_platform.competitive_calendars_city_41 (target_date, unit_id);
commit;

drop table rm_platform.competitive_calendars_city_42;
create table rm_platform.competitive_calendars_city_42 as (select * from rm_platform.competitive_calendars where city_id = 42);
commit;
create index idx_cc_c_42_ucid_unit on rm_platform.competitive_calendars_city_42 (sonder_ucid, unit_id) ;
create index idx_cc_c_42_target_unit on rm_platform.competitive_calendars_city_42 (target_date, unit_id);
commit;

drop table rm_platform.competitive_calendars_city_43;
create table rm_platform.competitive_calendars_city_43 as (select * from rm_platform.competitive_calendars where city_id = 43);
commit;
create index idx_cc_c_43_ucid_unit on rm_platform.competitive_calendars_city_43 (sonder_ucid, unit_id) ;
create index idx_cc_c_43_target_unit on rm_platform.competitive_calendars_city_43 (target_date, unit_id);
commit;

drop table rm_platform.competitive_calendars_city_44;
create table rm_platform.competitive_calendars_city_44 as (select * from rm_platform.competitive_calendars where city_id = 44);
commit;
create index idx_cc_c_44_ucid_unit on rm_platform.competitive_calendars_city_44 (sonder_ucid, unit_id) ;
create index idx_cc_c_44_target_unit on rm_platform.competitive_calendars_city_44 (target_date, unit_id);
commit;

drop table rm_platform.competitive_calendars_city_45;
create table rm_platform.competitive_calendars_city_45 as (select * from rm_platform.competitive_calendars where city_id = 45);
commit;
create index idx_cc_c_45_ucid_unit on rm_platform.competitive_calendars_city_45 (sonder_ucid, unit_id) ;
create index idx_cc_c_45_target_unit on rm_platform.competitive_calendars_city_45 (target_date, unit_id);
commit;

drop table rm_platform.competitive_calendars_city_46;
create table rm_platform.competitive_calendars_city_46 as (select * from rm_platform.competitive_calendars where city_id = 46);
commit;
create index idx_cc_c_46_ucid_unit on rm_platform.competitive_calendars_city_46 (sonder_ucid, unit_id) ;
create index idx_cc_c_46_target_unit on rm_platform.competitive_calendars_city_46 (target_date, unit_id);
commit;

drop table rm_platform.competitive_calendars_city_47;
create table rm_platform.competitive_calendars_city_47 as (select * from rm_platform.competitive_calendars where city_id = 47);
commit;
create index idx_cc_c_47_ucid_unit on rm_platform.competitive_calendars_city_47 (sonder_ucid, unit_id) ;
create index idx_cc_c_47_target_unit on rm_platform.competitive_calendars_city_47 (target_date, unit_id);
commit;

drop table rm_platform.competitive_calendars_city_48;
create table rm_platform.competitive_calendars_city_48 as (select * from rm_platform.competitive_calendars where city_id = 48);
commit;
create index idx_cc_c_48_ucid_unit on rm_platform.competitive_calendars_city_48 (sonder_ucid, unit_id) ;
create index idx_cc_c_48_target_unit on rm_platform.competitive_calendars_city_48 (target_date, unit_id);
commit;

drop table rm_platform.competitive_calendars_city_49;
create table rm_platform.competitive_calendars_city_49 as (select * from rm_platform.competitive_calendars where city_id = 49);
commit;
create index idx_cc_c_49_ucid_unit on rm_platform.competitive_calendars_city_49 (sonder_ucid, unit_id) ;
create index idx_cc_c_49_target_unit on rm_platform.competitive_calendars_city_49 (target_date, unit_id);
commit;

drop table rm_platform.competitive_calendars_city_50;
create table rm_platform.competitive_calendars_city_50 as (select * from rm_platform.competitive_calendars where city_id = 50);
commit;
create index idx_cc_c_50_ucid_unit on rm_platform.competitive_calendars_city_50 (sonder_ucid, unit_id) ;
create index idx_cc_c_50_target_unit on rm_platform.competitive_calendars_city_50 (target_date, unit_id);
commit;

drop table rm_platform.competitive_calendars_city_51;
create table rm_platform.competitive_calendars_city_51 as (select * from rm_platform.competitive_calendars where city_id = 51);
commit;
create index idx_cc_c_51_ucid_unit on rm_platform.competitive_calendars_city_51 (sonder_ucid, unit_id) ;
create index idx_cc_c_51_target_unit on rm_platform.competitive_calendars_city_51 (target_date, unit_id);
commit;

drop table rm_platform.competitive_calendars_city_52;
create table rm_platform.competitive_calendars_city_52 as (select * from rm_platform.competitive_calendars where city_id = 52);
commit;
create index idx_cc_c_52_ucid_unit on rm_platform.competitive_calendars_city_52 (sonder_ucid, unit_id) ;
create index idx_cc_c_52_target_unit on rm_platform.competitive_calendars_city_52 (target_date, unit_id);
commit;

drop table rm_platform.competitive_calendars_city_53;
create table rm_platform.competitive_calendars_city_53 as (select * from rm_platform.competitive_calendars where city_id = 53);
commit;
create index idx_cc_c_53_ucid_unit on rm_platform.competitive_calendars_city_53 (sonder_ucid, unit_id) ;
create index idx_cc_c_53_target_unit on rm_platform.competitive_calendars_city_53 (target_date, unit_id);
commit;

drop table rm_platform.competitive_calendars_city_54;
create table rm_platform.competitive_calendars_city_54 as (select * from rm_platform.competitive_calendars where city_id = 54);
commit;
create index idx_cc_c_54_ucid_unit on rm_platform.competitive_calendars_city_54 (sonder_ucid, unit_id) ;
create index idx_cc_c_54_target_unit on rm_platform.competitive_calendars_city_54 (target_date, unit_id);
commit;

drop table rm_platform.competitive_calendars_city_55;
create table rm_platform.competitive_calendars_city_55 as (select * from rm_platform.competitive_calendars where city_id = 55);
commit;
create index idx_cc_c_55_ucid_unit on rm_platform.competitive_calendars_city_55 (sonder_ucid, unit_id) ;
create index idx_cc_c_55_target_unit on rm_platform.competitive_calendars_city_55 (target_date, unit_id);
commit;

drop table rm_platform.competitive_calendars_city_56;
create table rm_platform.competitive_calendars_city_56 as (select * from rm_platform.competitive_calendars where city_id = 56);
commit;
create index idx_cc_c_56_ucid_unit on rm_platform.competitive_calendars_city_56 (sonder_ucid, unit_id) ;
create index idx_cc_c_56_target_unit on rm_platform.competitive_calendars_city_56 (target_date, unit_id);
commit;

drop table rm_platform.competitive_calendars_city_57;
create table rm_platform.competitive_calendars_city_57 as (select * from rm_platform.competitive_calendars where city_id = 57);
commit;
create index idx_cc_c_57_ucid_unit on rm_platform.competitive_calendars_city_57 (sonder_ucid, unit_id) ;
create index idx_cc_c_57_target_unit on rm_platform.competitive_calendars_city_57 (target_date, unit_id);
commit;

drop table rm_platform.competitive_calendars_city_58;
create table rm_platform.competitive_calendars_city_58 as (select * from rm_platform.competitive_calendars where city_id = 58);
commit;
create index idx_cc_c_58_ucid_unit on rm_platform.competitive_calendars_city_58 (sonder_ucid, unit_id) ;
create index idx_cc_c_58_target_unit on rm_platform.competitive_calendars_city_58 (target_date, unit_id);
commit;

drop table rm_platform.competitive_calendars_city_59;
create table rm_platform.competitive_calendars_city_59 as (select * from rm_platform.competitive_calendars where city_id = 59);
commit;
create index idx_cc_c_59_ucid_unit on rm_platform.competitive_calendars_city_59 (sonder_ucid, unit_id) ;
create index idx_cc_c_59_target_unit on rm_platform.competitive_calendars_city_59 (target_date, unit_id);
commit;

drop table rm_platform.competitive_calendars_city_60;
create table rm_platform.competitive_calendars_city_60 as (select * from rm_platform.competitive_calendars where city_id = 60);
commit;
create index idx_cc_c_60_ucid_unit on rm_platform.competitive_calendars_city_60 (sonder_ucid, unit_id) ;
create index idx_cc_c_60_target_unit on rm_platform.competitive_calendars_city_60 (target_date, unit_id);
commit;

drop table rm_platform.competitive_calendars_city_61;
create table rm_platform.competitive_calendars_city_61 as (select * from rm_platform.competitive_calendars where city_id = 61);
commit;
create index idx_cc_c_61_ucid_unit on rm_platform.competitive_calendars_city_61 (sonder_ucid, unit_id) ;
create index idx_cc_c_61_target_unit on rm_platform.competitive_calendars_city_61 (target_date, unit_id);
commit;

drop table rm_platform.competitive_calendars_city_62;
create table rm_platform.competitive_calendars_city_62 as (select * from rm_platform.competitive_calendars where city_id = 62);
commit;
create index idx_cc_c_62_ucid_unit on rm_platform.competitive_calendars_city_62 (sonder_ucid, unit_id) ;
create index idx_cc_c_62_target_unit on rm_platform.competitive_calendars_city_62 (target_date, unit_id);
commit;

drop table rm_platform.competitive_calendars_city_63;
create table rm_platform.competitive_calendars_city_63 as (select * from rm_platform.competitive_calendars where city_id = 63);
commit;
create index idx_cc_c_63_ucid_unit on rm_platform.competitive_calendars_city_63 (sonder_ucid, unit_id) ;
create index idx_cc_c_63_target_unit on rm_platform.competitive_calendars_city_63 (target_date, unit_id);
commit;

drop table rm_platform.competitive_calendars_city_64;
create table rm_platform.competitive_calendars_city_64 as (select * from rm_platform.competitive_calendars where city_id = 64);
commit;
create index idx_cc_c_64_ucid_unit on rm_platform.competitive_calendars_city_64 (sonder_ucid, unit_id) ;
create index idx_cc_c_64_target_unit on rm_platform.competitive_calendars_city_64 (target_date, unit_id);
commit;

drop table rm_platform.competitive_calendars_city_65;
create table rm_platform.competitive_calendars_city_65 as (select * from rm_platform.competitive_calendars where city_id = 65);
commit;
create index idx_cc_c_65_ucid_unit on rm_platform.competitive_calendars_city_65 (sonder_ucid, unit_id) ;
create index idx_cc_c_65_target_unit on rm_platform.competitive_calendars_city_65 (target_date, unit_id);
commit;

drop table rm_platform.competitive_calendars_city_66;
create table rm_platform.competitive_calendars_city_66 as (select * from rm_platform.competitive_calendars where city_id = 66);
commit;
create index idx_cc_c_66_ucid_unit on rm_platform.competitive_calendars_city_66 (sonder_ucid, unit_id) ;
create index idx_cc_c_66_target_unit on rm_platform.competitive_calendars_city_66 (target_date, unit_id);
commit;

drop table rm_platform.competitive_calendars_city_67;
create table rm_platform.competitive_calendars_city_67 as (select * from rm_platform.competitive_calendars where city_id = 67);
commit;
create index idx_cc_c_67_ucid_unit on rm_platform.competitive_calendars_city_67 (sonder_ucid, unit_id) ;
create index idx_cc_c_67_target_unit on rm_platform.competitive_calendars_city_67 (target_date, unit_id);
commit;

drop table rm_platform.competitive_calendars_city_68;
create table rm_platform.competitive_calendars_city_68 as (select * from rm_platform.competitive_calendars where city_id = 68);
commit;
create index idx_cc_c_68_ucid_unit on rm_platform.competitive_calendars_city_68 (sonder_ucid, unit_id) ;
create index idx_cc_c_68_target_unit on rm_platform.competitive_calendars_city_68 (target_date, unit_id);
commit;

drop table rm_platform.competitive_calendars_city_69;
create table rm_platform.competitive_calendars_city_69 as (select * from rm_platform.competitive_calendars where city_id = 69);
commit;
create index idx_cc_c_69_ucid_unit on rm_platform.competitive_calendars_city_69 (sonder_ucid, unit_id) ;
create index idx_cc_c_69_target_unit on rm_platform.competitive_calendars_city_69 (target_date, unit_id);
commit;

drop table rm_platform.competitive_calendars_city_70;
create table rm_platform.competitive_calendars_city_70 as (select * from rm_platform.competitive_calendars where city_id = 70);
commit;
create index idx_cc_c_70_ucid_unit on rm_platform.competitive_calendars_city_70 (sonder_ucid, unit_id) ;
create index idx_cc_c_70_target_unit on rm_platform.competitive_calendars_city_70 (target_date, unit_id);
commit;

drop table rm_platform.competitive_calendars_city_71;
create table rm_platform.competitive_calendars_city_71 as (select * from rm_platform.competitive_calendars where city_id = 71);
commit;
create index idx_cc_c_71_ucid_unit on rm_platform.competitive_calendars_city_71 (sonder_ucid, unit_id) ;
create index idx_cc_c_71_target_unit on rm_platform.competitive_calendars_city_71 (target_date, unit_id);
commit;
