-- MySQL dump 10.13  Distrib 8.0.44, for Win64 (x86_64)
--
-- Host: localhost    Database: project_db
-- ------------------------------------------------------
-- Server version	8.0.44

/*!40101 SET @OLD_CHARACTER_SET_CLIENT=@@CHARACTER_SET_CLIENT */;
/*!40101 SET @OLD_CHARACTER_SET_RESULTS=@@CHARACTER_SET_RESULTS */;
/*!40101 SET @OLD_COLLATION_CONNECTION=@@COLLATION_CONNECTION */;
/*!50503 SET NAMES utf8mb4 */;
/*!40103 SET @OLD_TIME_ZONE=@@TIME_ZONE */;
/*!40103 SET TIME_ZONE='+00:00' */;
/*!40014 SET @OLD_UNIQUE_CHECKS=@@UNIQUE_CHECKS, UNIQUE_CHECKS=0 */;
/*!40014 SET @OLD_FOREIGN_KEY_CHECKS=@@FOREIGN_KEY_CHECKS, FOREIGN_KEY_CHECKS=0 */;
/*!40101 SET @OLD_SQL_MODE=@@SQL_MODE, SQL_MODE='NO_AUTO_VALUE_ON_ZERO' */;
/*!40111 SET @OLD_SQL_NOTES=@@SQL_NOTES, SQL_NOTES=0 */;

--
-- Temporary view structure for view `activetas`
--

DROP TABLE IF EXISTS `activetas`;
/*!50001 DROP VIEW IF EXISTS `activetas`*/;
SET @saved_cs_client     = @@character_set_client;
/*!50503 SET character_set_client = utf8mb4 */;
/*!50001 CREATE VIEW `activetas` AS SELECT 
 1 AS `name`,
 1 AS `email`*/;
SET character_set_client = @saved_cs_client;

--
-- Table structure for table `admin`
--

DROP TABLE IF EXISTS `admin`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `admin` (
  `admin_id` int NOT NULL AUTO_INCREMENT,
  `name` varchar(100) NOT NULL,
  `email` varchar(100) NOT NULL,
  `user_id` int DEFAULT NULL,
  PRIMARY KEY (`admin_id`),
  UNIQUE KEY `email` (`email`),
  UNIQUE KEY `user_id` (`user_id`),
  CONSTRAINT `admin_ibfk_1` FOREIGN KEY (`user_id`) REFERENCES `useraccount` (`user_id`) ON DELETE CASCADE
) ENGINE=InnoDB AUTO_INCREMENT=2 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `admin`
--

LOCK TABLES `admin` WRITE;
/*!40000 ALTER TABLE `admin` DISABLE KEYS */;
INSERT INTO `admin` VALUES (1,'System Administrator','admin@iiitd.ac.in',3);
/*!40000 ALTER TABLE `admin` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `assignment`
--

DROP TABLE IF EXISTS `assignment`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `assignment` (
  `assignment_id` int NOT NULL AUTO_INCREMENT,
  `title` varchar(200) NOT NULL,
  `description` text,
  `due_date` datetime NOT NULL,
  `created_date` datetime DEFAULT CURRENT_TIMESTAMP,
  `offering_id` int NOT NULL,
  `max_score` int DEFAULT '100',
  PRIMARY KEY (`assignment_id`),
  KEY `idx_assignment_offering` (`offering_id`),
  CONSTRAINT `assignment_ibfk_1` FOREIGN KEY (`offering_id`) REFERENCES `courseoffering` (`offering_id`)
) ENGINE=InnoDB AUTO_INCREMENT=18 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `assignment`
--

LOCK TABLES `assignment` WRITE;
/*!40000 ALTER TABLE `assignment` DISABLE KEYS */;
INSERT INTO `assignment` VALUES (1,'Project Scope Report','Document project scope, methodology, SQL queries and application design','2026-01-19 23:59:59','2026-03-14 17:42:52',1,40),(2,'Project Scope Report','Document project scope, methodology, SQL queries and application design','2026-01-19 23:59:59','2026-03-14 17:42:52',2,40),(3,'Conceptual Model Design','Design conceptual model and convert it to relational model','2026-01-23 23:59:59','2026-03-14 17:42:52',1,60),(4,'Conceptual Model Design','Design conceptual model and convert it to relational model','2026-01-23 23:59:59','2026-03-14 17:42:52',2,60),(5,'Database Schema & Data Population','Create database schema with constraints and populate simulated data','2026-01-31 23:59:59','2026-03-14 17:43:21',1,100),(6,'Database Schema & Data Population','Create database schema with constraints and populate simulated data','2026-01-31 23:59:59','2026-03-14 17:43:21',2,100),(7,'Testing',NULL,'2026-04-18 23:59:00','2026-04-18 12:00:44',2,100),(8,'Testing 2',NULL,'2026-04-18 23:59:00','2026-04-18 12:24:35',2,100),(9,'oijasdo',NULL,'2026-04-18 23:59:00','2026-04-18 19:03:59',5,100),(10,'dsadsa',NULL,'2026-04-18 20:20:00','2026-04-18 20:19:36',5,20),(11,'dfsxdsf',NULL,'2026-04-18 21:39:00','2026-04-18 20:39:35',5,50),(12,'Projec1',NULL,'2026-04-18 23:59:00','2026-04-18 21:40:17',6,50),(13,'S1',NULL,'2026-04-17 21:42:00','2026-04-18 21:42:16',6,30),(14,'S1',NULL,'2026-04-17 21:43:00','2026-04-18 21:43:50',5,40),(15,'S2',NULL,'2026-04-17 21:45:00','2026-04-18 21:45:50',5,50),(16,'A1',NULL,'2026-04-17 21:49:00','2026-04-18 21:49:43',5,50),(17,'ASS1',NULL,'2026-04-17 21:55:00','2026-04-18 21:55:41',5,50);
/*!40000 ALTER TABLE `assignment` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `course`
--

DROP TABLE IF EXISTS `course`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `course` (
  `course_id` int NOT NULL AUTO_INCREMENT,
  `course_code` varchar(20) NOT NULL,
  `course_name` varchar(100) NOT NULL,
  `department` varchar(50) NOT NULL,
  PRIMARY KEY (`course_id`),
  UNIQUE KEY `course_code` (`course_code`)
) ENGINE=InnoDB AUTO_INCREMENT=6 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `course`
--

LOCK TABLES `course` WRITE;
/*!40000 ALTER TABLE `course` DISABLE KEYS */;
INSERT INTO `course` VALUES (1,'CSE202','Fundamentals of Database Systems','CSE'),(2,'CSE222','Analysis and Design of Algorithms','CSE'),(3,'CSE201','Advanced Programming','CSE'),(4,'DES206','Prototyping Interactive Systems','HCI'),(5,'CSE101','DSA','Computer Science');
/*!40000 ALTER TABLE `course` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `courseoffering`
--

DROP TABLE IF EXISTS `courseoffering`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `courseoffering` (
  `offering_id` int NOT NULL AUTO_INCREMENT,
  `academic_year` varchar(10) NOT NULL,
  `semester` varchar(10) NOT NULL,
  `course_id` int NOT NULL,
  `section_id` int NOT NULL,
  `instructor_id` int NOT NULL,
  PRIMARY KEY (`offering_id`),
  UNIQUE KEY `course_id` (`course_id`,`section_id`,`academic_year`,`semester`),
  UNIQUE KEY `instructor_id` (`instructor_id`,`academic_year`,`semester`),
  KEY `section_id` (`section_id`),
  CONSTRAINT `courseoffering_ibfk_1` FOREIGN KEY (`course_id`) REFERENCES `course` (`course_id`),
  CONSTRAINT `courseoffering_ibfk_2` FOREIGN KEY (`section_id`) REFERENCES `section` (`section_id`),
  CONSTRAINT `courseoffering_ibfk_3` FOREIGN KEY (`instructor_id`) REFERENCES `instructor` (`instructor_id`)
) ENGINE=InnoDB AUTO_INCREMENT=7 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `courseoffering`
--

LOCK TABLES `courseoffering` WRITE;
/*!40000 ALTER TABLE `courseoffering` DISABLE KEYS */;
INSERT INTO `courseoffering` VALUES (1,'2026-27','Winter',1,1,1),(2,'2026-27','Winter',1,2,2),(3,'2026-27','Monsoon',3,1,3),(4,'2026-27','Spring',4,1,4),(5,'2026-27','Summer',5,1,5),(6,'2026-27','Summer',5,2,6);
/*!40000 ALTER TABLE `courseoffering` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `enrollment`
--

DROP TABLE IF EXISTS `enrollment`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `enrollment` (
  `enrollment_id` int NOT NULL AUTO_INCREMENT,
  `student_id` int NOT NULL,
  `offering_id` int NOT NULL,
  `status` varchar(20) DEFAULT NULL,
  `group_no` varchar(10) DEFAULT NULL,
  PRIMARY KEY (`enrollment_id`),
  UNIQUE KEY `student_id` (`student_id`,`offering_id`),
  KEY `offering_id` (`offering_id`),
  KEY `idx_enrollment_student` (`student_id`),
  CONSTRAINT `enrollment_ibfk_1` FOREIGN KEY (`student_id`) REFERENCES `student` (`student_id`),
  CONSTRAINT `enrollment_ibfk_2` FOREIGN KEY (`offering_id`) REFERENCES `courseoffering` (`offering_id`)
) ENGINE=InnoDB AUTO_INCREMENT=12 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `enrollment`
--

LOCK TABLES `enrollment` WRITE;
/*!40000 ALTER TABLE `enrollment` DISABLE KEYS */;
INSERT INTO `enrollment` VALUES (1,3,1,'Registered','9'),(2,4,1,'Registered','1'),(3,5,1,'Registered','1'),(4,1,2,'Registered','9'),(5,2,2,'Registered','9'),(6,6,2,'Registered','1'),(7,7,1,'Registered','9'),(8,1,4,'Registered','1'),(9,17,5,'Registered',NULL),(10,18,5,'Registered',NULL),(11,19,5,'Registered',NULL);
/*!40000 ALTER TABLE `enrollment` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `instructor`
--

DROP TABLE IF EXISTS `instructor`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `instructor` (
  `instructor_id` int NOT NULL AUTO_INCREMENT,
  `name` varchar(100) NOT NULL,
  `email` varchar(100) NOT NULL,
  `department` varchar(50) DEFAULT NULL,
  `user_id` int DEFAULT NULL,
  PRIMARY KEY (`instructor_id`),
  UNIQUE KEY `email` (`email`),
  UNIQUE KEY `user_id` (`user_id`),
  CONSTRAINT `instructor_ibfk_1` FOREIGN KEY (`user_id`) REFERENCES `useraccount` (`user_id`) ON DELETE CASCADE
) ENGINE=InnoDB AUTO_INCREMENT=7 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `instructor`
--

LOCK TABLES `instructor` WRITE;
/*!40000 ALTER TABLE `instructor` DISABLE KEYS */;
INSERT INTO `instructor` VALUES (1,'Prof. Mukesh Mohania','mukesh@iiitd.ac.in','CSE',1),(2,'Prof. Vikram Goyal','vikram@iiitd.ac.in','CSE',2),(3,'Sambuddho Chakravarty','sambuddho@iiitd.ac.in','CSE',14),(4,'Prof. Richa Gupta','richa.gupta@iiitd.ac.in','HCI',16),(5,'Prof Gautam Shroff','gautamshroff@iiitd.ac.in','CSE',27),(6,'Prof Ojaswa Sharma','ojaswasharma@iiitd.ac.in','CSE',29);
/*!40000 ALTER TABLE `instructor` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `section`
--

DROP TABLE IF EXISTS `section`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `section` (
  `section_id` int NOT NULL AUTO_INCREMENT,
  `section_name` varchar(10) NOT NULL,
  PRIMARY KEY (`section_id`)
) ENGINE=InnoDB AUTO_INCREMENT=3 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `section`
--

LOCK TABLES `section` WRITE;
/*!40000 ALTER TABLE `section` DISABLE KEYS */;
INSERT INTO `section` VALUES (1,'A'),(2,'B');
/*!40000 ALTER TABLE `section` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `similarityreport`
--

DROP TABLE IF EXISTS `similarityreport`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `similarityreport` (
  `report_id` int NOT NULL AUTO_INCREMENT,
  `new_submission_id` int NOT NULL,
  `old_submission_id` int NOT NULL,
  `similarity_percentage` decimal(5,2) NOT NULL,
  `threshold_used` decimal(5,2) DEFAULT NULL,
  `is_flagged` tinyint(1) DEFAULT '0',
  `compared_at` datetime DEFAULT NULL,
  `least_id` int GENERATED ALWAYS AS (least(`new_submission_id`,`old_submission_id`)) VIRTUAL,
  `greatest_id` int GENERATED ALWAYS AS (greatest(`new_submission_id`,`old_submission_id`)) VIRTUAL,
  PRIMARY KEY (`report_id`),
  UNIQUE KEY `unique_unordered_pair` (`least_id`,`greatest_id`),
  KEY `idx_similarity_new` (`new_submission_id`),
  KEY `idx_similarity_old` (`old_submission_id`),
  CONSTRAINT `similarityreport_ibfk_1` FOREIGN KEY (`new_submission_id`) REFERENCES `submission` (`submission_id`) ON DELETE CASCADE,
  CONSTRAINT `similarityreport_ibfk_2` FOREIGN KEY (`old_submission_id`) REFERENCES `submission` (`submission_id`) ON DELETE CASCADE,
  CONSTRAINT `chk_different_submissions` CHECK ((`new_submission_id` <> `old_submission_id`))
) ENGINE=InnoDB AUTO_INCREMENT=58 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `similarityreport`
--

LOCK TABLES `similarityreport` WRITE;
/*!40000 ALTER TABLE `similarityreport` DISABLE KEYS */;
INSERT INTO `similarityreport` (`report_id`, `new_submission_id`, `old_submission_id`, `similarity_percentage`, `threshold_used`, `is_flagged`, `compared_at`) VALUES (37,37,38,100.00,75.00,1,'2026-04-18 05:04:39'),(38,37,40,100.00,75.00,1,'2026-04-18 05:04:39'),(39,43,42,100.00,75.00,1,'2026-04-18 12:03:23'),(40,44,42,10.49,75.00,0,'2026-04-18 12:03:27'),(41,44,43,10.49,75.00,0,'2026-04-18 12:03:27'),(42,46,45,100.00,75.00,1,'2026-04-18 12:26:06'),(43,47,45,10.49,75.00,0,'2026-04-18 12:26:25'),(44,47,46,10.49,75.00,0,'2026-04-18 12:26:25'),(45,49,48,100.00,75.00,1,'2026-04-18 19:05:38'),(46,50,48,10.49,75.00,0,'2026-04-18 19:05:38'),(47,50,49,10.49,75.00,0,'2026-04-18 19:05:39'),(48,52,51,100.00,75.00,1,'2026-04-18 20:20:22'),(49,53,51,10.49,75.00,0,'2026-04-18 20:20:41'),(50,53,52,10.49,75.00,0,'2026-04-18 20:20:41'),(51,55,54,100.00,75.00,1,'2026-04-18 20:40:22'),(52,56,54,10.49,75.00,0,'2026-04-18 20:40:44'),(53,56,55,10.49,75.00,0,'2026-04-18 20:40:44'),(54,58,57,10.49,75.00,0,'2026-04-18 21:44:15'),(55,60,59,10.49,75.00,0,'2026-04-18 21:46:18'),(56,62,61,10.49,75.00,0,'2026-04-18 21:50:09'),(57,64,63,100.00,75.00,1,'2026-04-18 21:56:13');
/*!40000 ALTER TABLE `similarityreport` ENABLE KEYS */;
UNLOCK TABLES;
/*!50003 SET @saved_cs_client      = @@character_set_client */ ;
/*!50003 SET @saved_cs_results     = @@character_set_results */ ;
/*!50003 SET @saved_col_connection = @@collation_connection */ ;
/*!50003 SET character_set_client  = utf8mb4 */ ;
/*!50003 SET character_set_results = utf8mb4 */ ;
/*!50003 SET collation_connection  = utf8mb4_0900_ai_ci */ ;
/*!50003 SET @saved_sql_mode       = @@sql_mode */ ;
/*!50003 SET sql_mode              = 'ONLY_FULL_GROUP_BY,STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION' */ ;
DELIMITER ;;
/*!50003 CREATE*/ /*!50017 DEFINER=`root`@`localhost`*/ /*!50003 TRIGGER `auto_flag_plagiarism` BEFORE INSERT ON `similarityreport` FOR EACH ROW BEGIN
    -- Ensure a comparison timestamp exists
    IF NEW.compared_at IS NULL THEN
        SET NEW.compared_at = CURRENT_TIMESTAMP;
    END IF;

    -- Evaluate the condition: Does the similarity meet or exceed the threshold?
    IF NEW.similarity_percentage >= NEW.threshold_used THEN
        SET NEW.is_flagged = 1;
    ELSE
        SET NEW.is_flagged = 0;
    END IF;
END */;;
DELIMITER ;
/*!50003 SET sql_mode              = @saved_sql_mode */ ;
/*!50003 SET character_set_client  = @saved_cs_client */ ;
/*!50003 SET character_set_results = @saved_cs_results */ ;
/*!50003 SET collation_connection  = @saved_col_connection */ ;
/*!50003 SET @saved_cs_client      = @@character_set_client */ ;
/*!50003 SET @saved_cs_results     = @@character_set_results */ ;
/*!50003 SET @saved_col_connection = @@collation_connection */ ;
/*!50003 SET character_set_client  = utf8mb4 */ ;
/*!50003 SET character_set_results = utf8mb4 */ ;
/*!50003 SET collation_connection  = utf8mb4_0900_ai_ci */ ;
/*!50003 SET @saved_sql_mode       = @@sql_mode */ ;
/*!50003 SET sql_mode              = 'ONLY_FULL_GROUP_BY,STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION' */ ;
DELIMITER ;;
/*!50003 CREATE*/ /*!50017 DEFINER=`root`@`localhost`*/ /*!50003 TRIGGER `validate_assignment_match` BEFORE INSERT ON `similarityreport` FOR EACH ROW BEGIN
    DECLARE sub1_assignment_id INT;
    DECLARE sub2_assignment_id INT;

    -- Get assignment IDs for both submissions
    SELECT assignment_id INTO sub1_assignment_id FROM submission WHERE submission_id = NEW.new_submission_id;
    SELECT assignment_id INTO sub2_assignment_id FROM submission WHERE submission_id = NEW.old_submission_id;

    -- If they don't match, block the insert
    IF sub1_assignment_id <> sub2_assignment_id THEN
        SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'Error: Cannot compare submissions from different assignments.';
    END IF;
END */;;
DELIMITER ;
/*!50003 SET sql_mode              = @saved_sql_mode */ ;
/*!50003 SET character_set_client  = @saved_cs_client */ ;
/*!50003 SET character_set_results = @saved_cs_results */ ;
/*!50003 SET collation_connection  = @saved_col_connection */ ;

--
-- Table structure for table `student`
--

DROP TABLE IF EXISTS `student`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `student` (
  `student_id` int NOT NULL AUTO_INCREMENT,
  `name` varchar(100) NOT NULL,
  `email` varchar(100) NOT NULL,
  `branch` varchar(50) DEFAULT NULL,
  `batch` int DEFAULT NULL,
  `current_year` int DEFAULT NULL,
  `user_id` int DEFAULT NULL,
  `roll_number` varchar(20) NOT NULL,
  PRIMARY KEY (`student_id`),
  UNIQUE KEY `email` (`email`),
  UNIQUE KEY `roll_number` (`roll_number`),
  UNIQUE KEY `user_id` (`user_id`),
  CONSTRAINT `student_ibfk_1` FOREIGN KEY (`user_id`) REFERENCES `useraccount` (`user_id`) ON DELETE CASCADE
) ENGINE=InnoDB AUTO_INCREMENT=43 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `student`
--

LOCK TABLES `student` WRITE;
/*!40000 ALTER TABLE `student` DISABLE KEYS */;
INSERT INTO `student` VALUES (1,'Daksh Kumar','daksh24169@iiitd.ac.in','CSD',2024,2,7,'2024169'),(2,'Tanish Garoo','tanish24578@iiitd.ac.in','CSD',2024,2,8,'2024578'),(3,'Shivanshu Kumar Singh','shivanshu24533@iiitd.ac.in','CSE',2024,2,9,'2024533'),(4,'Chitraksh Bhatia','chitraksh24164@iiitd.ac.in','CSE',2024,2,10,'2024164'),(5,'Emad Tariq','emad24206@iiitd.ac.in','CSE',2024,2,11,'2024206'),(6,'Jazl Anwar','jazl24283@iiitd.ac.in','CSAM',2024,2,12,'2024283'),(7,'Divyaraj Singh Chauhan','divyaraj24204@iiitd.ac.in','CSAM',2024,2,13,'2024204'),(8,'Naveen Jangra','naveen24375@iiitd.ac.in','CSB',2024,2,15,'2024375'),(17,'xyz','XYZ@iiitd.ac.in','CSD',2024,2,25,'2023123'),(18,'abc','abc@iiitd.ac.in','CSE',2024,2,26,'2024500'),(33,'aksaht ','akshat24058@iiitd.ac.in','ece',2024,2,52,'2024058'),(36,'Yash ','yash24600@iiitd.ac.in','ece',2024,2,55,'2024600'),(39,'Akash ','akash24050@iiitd.ac.in','EVE ',2024,2,59,'2024050'),(42,'Aniket ','aniket24075@iiitd.ac.in','CSAI ',2024,2,62,'2024075');
/*!40000 ALTER TABLE `student` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `submission`
--

DROP TABLE IF EXISTS `submission`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `submission` (
  `submission_id` int NOT NULL AUTO_INCREMENT,
  `student_id` int NOT NULL,
  `assignment_id` int NOT NULL,
  `submitted_at` datetime DEFAULT NULL,
  `file_path` varchar(255) DEFAULT NULL,
  `is_late` tinyint(1) DEFAULT '0',
  `score` int DEFAULT NULL,
  `graded_by_ta_id` int DEFAULT NULL,
  PRIMARY KEY (`submission_id`),
  UNIQUE KEY `student_id` (`student_id`,`assignment_id`),
  KEY `graded_by_ta_id` (`graded_by_ta_id`),
  KEY `idx_submission_student` (`student_id`),
  KEY `idx_submission_assignment` (`assignment_id`),
  KEY `idx_submission_late` (`is_late`),
  CONSTRAINT `submission_ibfk_1` FOREIGN KEY (`student_id`) REFERENCES `student` (`student_id`) ON DELETE CASCADE,
  CONSTRAINT `submission_ibfk_2` FOREIGN KEY (`assignment_id`) REFERENCES `assignment` (`assignment_id`) ON DELETE CASCADE,
  CONSTRAINT `submission_ibfk_3` FOREIGN KEY (`graded_by_ta_id`) REFERENCES `teachingassistant` (`ta_id`) ON DELETE SET NULL
) ENGINE=InnoDB AUTO_INCREMENT=65 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `submission`
--

LOCK TABLES `submission` WRITE;
/*!40000 ALTER TABLE `submission` DISABLE KEYS */;
INSERT INTO `submission` VALUES (37,1,2,'2026-04-18 04:00:41','C:\\Users\\Daksh Sheoran\\Documents\\Submissions\\2_1.pdf',1,36,NULL),(38,2,2,'2026-04-18 04:00:58','C:\\Users\\Daksh Sheoran\\Documents\\Submissions\\2_2.pdf',1,NULL,NULL),(39,5,1,'2026-04-18 04:21:35','C:\\Users\\Daksh Sheoran\\Documents\\Submissions\\1_5.pdf',1,35,NULL),(40,6,2,'2026-04-18 04:22:57','C:\\Users\\Daksh Sheoran\\Documents\\Submissions\\2_6.pdf',1,NULL,NULL),(41,7,1,'2026-04-18 04:51:39','C:\\Users\\Daksh Sheoran\\Documents\\Submissions\\1_7.pdf',1,45,NULL),(42,1,7,'2026-04-18 12:01:36','C:\\Users\\Daksh Sheoran\\Documents\\Submissions\\7_1.pdf',0,0,1),(43,2,7,'2026-04-18 12:02:31','C:\\Users\\Daksh Sheoran\\Documents\\Submissions\\7_2.pdf',0,0,1),(44,6,7,'2026-04-18 12:03:19','C:\\Users\\Daksh Sheoran\\Documents\\Submissions\\7_6.pdf',0,100,1),(45,1,8,'2026-04-18 12:25:33','C:\\Users\\Daksh Sheoran\\Documents\\Submissions\\8_1.pdf',0,NULL,NULL),(46,2,8,'2026-04-18 12:26:06','C:\\Users\\Daksh Sheoran\\Documents\\Submissions\\8_2.pdf',0,NULL,NULL),(47,6,8,'2026-04-18 12:26:24','C:\\Users\\Daksh Sheoran\\Documents\\Submissions\\8_6.pdf',0,NULL,NULL),(48,18,9,'2026-04-18 19:04:27','C:\\Users\\Daksh Sheoran\\Documents\\Submissions\\9_18.pdf',0,NULL,NULL),(49,17,9,'2026-04-18 19:04:47','C:\\Users\\Daksh Sheoran\\Documents\\Submissions\\9_17.pdf',0,NULL,NULL),(50,19,9,'2026-04-18 19:05:06','C:\\Users\\Daksh Sheoran\\Documents\\Submissions\\9_19.pdf',0,NULL,NULL),(51,17,10,'2026-04-18 20:20:03','C:\\Users\\Daksh Sheoran\\Documents\\Submissions\\10_17.pdf',1,NULL,NULL),(52,19,10,'2026-04-18 20:20:22','C:\\Users\\Daksh Sheoran\\Documents\\Submissions\\10_19.pdf',1,NULL,NULL),(53,18,10,'2026-04-18 20:20:41','C:\\Users\\Daksh Sheoran\\Documents\\Submissions\\10_18.pdf',1,NULL,NULL),(54,18,11,'2026-04-18 20:40:10','C:\\Users\\Daksh Sheoran\\Documents\\Submissions\\11_18.pdf',0,NULL,NULL),(55,19,11,'2026-04-18 20:40:21','C:\\Users\\Daksh Sheoran\\Documents\\Submissions\\11_19.pdf',0,NULL,NULL),(56,17,11,'2026-04-18 20:40:44','C:\\Users\\Daksh Sheoran\\Documents\\Submissions\\11_17.pdf',0,NULL,NULL),(57,18,14,'2026-04-18 21:44:02','C:\\Users\\Daksh Sheoran\\Documents\\Submissions\\14_18.pdf',1,33,NULL),(58,17,14,'2026-04-18 21:44:15','C:\\Users\\Daksh Sheoran\\Documents\\Submissions\\14_17.pdf',1,NULL,NULL),(59,17,15,'2026-04-18 21:46:06','C:\\Users\\Daksh Sheoran\\Documents\\Submissions\\15_17.pdf',1,NULL,NULL),(60,18,15,'2026-04-18 21:46:18','C:\\Users\\Daksh Sheoran\\Documents\\Submissions\\15_18.pdf',1,NULL,NULL),(61,18,16,'2026-04-18 21:49:58','C:\\Users\\Daksh Sheoran\\Documents\\Submissions\\16_18.pdf',1,NULL,NULL),(62,17,16,'2026-04-18 21:50:09','C:\\Users\\Daksh Sheoran\\Documents\\Submissions\\16_17.pdf',1,NULL,NULL),(63,18,17,'2026-04-18 21:55:58','C:\\Users\\Daksh Sheoran\\Documents\\Submissions\\17_18.pdf',1,NULL,NULL),(64,17,17,'2026-04-18 21:56:13','C:\\Users\\Daksh Sheoran\\Documents\\Submissions\\17_17.pdf',1,5,NULL);
/*!40000 ALTER TABLE `submission` ENABLE KEYS */;
UNLOCK TABLES;
/*!50003 SET @saved_cs_client      = @@character_set_client */ ;
/*!50003 SET @saved_cs_results     = @@character_set_results */ ;
/*!50003 SET @saved_col_connection = @@collation_connection */ ;
/*!50003 SET character_set_client  = utf8mb4 */ ;
/*!50003 SET character_set_results = utf8mb4 */ ;
/*!50003 SET collation_connection  = utf8mb4_0900_ai_ci */ ;
/*!50003 SET @saved_sql_mode       = @@sql_mode */ ;
/*!50003 SET sql_mode              = 'ONLY_FULL_GROUP_BY,STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION' */ ;
DELIMITER ;;
/*!50003 CREATE*/ /*!50017 DEFINER=`root`@`localhost`*/ /*!50003 TRIGGER `check_late_submission` BEFORE INSERT ON `submission` FOR EACH ROW BEGIN
    DECLARE assign_due_date DATETIME;
    
    -- Fetch the due date from the parent assignment table
    SELECT due_date INTO assign_due_date
    FROM assignment
    WHERE assignment_id = NEW.assignment_id;
    
    -- Ensure a submission time exists
    IF NEW.submitted_at IS NULL THEN
        SET NEW.submitted_at = CURRENT_TIMESTAMP;
    END IF;
    
    -- Evaluate the condition: Is the submission time past the deadline?
    IF NEW.submitted_at > assign_due_date THEN
        SET NEW.is_late = 1;
    ELSE
        SET NEW.is_late = 0;
    END IF;
END */;;
DELIMITER ;
/*!50003 SET sql_mode              = @saved_sql_mode */ ;
/*!50003 SET character_set_client  = @saved_cs_client */ ;
/*!50003 SET character_set_results = @saved_cs_results */ ;
/*!50003 SET collation_connection  = @saved_col_connection */ ;

--
-- Table structure for table `ta_assignment`
--

DROP TABLE IF EXISTS `ta_assignment`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `ta_assignment` (
  `ta_assignment_id` int NOT NULL AUTO_INCREMENT,
  `ta_id` int NOT NULL,
  `offering_id` int NOT NULL,
  `group_no` varchar(10) NOT NULL,
  PRIMARY KEY (`ta_assignment_id`),
  KEY `ta_id` (`ta_id`),
  KEY `idx_ta_assignment_offering` (`offering_id`),
  CONSTRAINT `ta_assignment_ibfk_1` FOREIGN KEY (`ta_id`) REFERENCES `teachingassistant` (`ta_id`),
  CONSTRAINT `ta_assignment_ibfk_2` FOREIGN KEY (`offering_id`) REFERENCES `courseoffering` (`offering_id`)
) ENGINE=InnoDB AUTO_INCREMENT=9 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `ta_assignment`
--

LOCK TABLES `ta_assignment` WRITE;
/*!40000 ALTER TABLE `ta_assignment` DISABLE KEYS */;
INSERT INTO `ta_assignment` VALUES (1,1,1,'9'),(2,1,2,'9'),(3,2,1,'1'),(4,2,2,'1'),(5,3,1,'1'),(6,3,2,'1'),(7,4,5,'0'),(8,4,6,'0');
/*!40000 ALTER TABLE `ta_assignment` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `teachingassistant`
--

DROP TABLE IF EXISTS `teachingassistant`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `teachingassistant` (
  `ta_id` int NOT NULL AUTO_INCREMENT,
  `name` varchar(100) NOT NULL,
  `email` varchar(100) NOT NULL,
  `branch` varchar(50) DEFAULT NULL,
  `program` varchar(20) DEFAULT NULL,
  `user_id` int DEFAULT NULL,
  `is_active` tinyint(1) DEFAULT '1',
  PRIMARY KEY (`ta_id`),
  UNIQUE KEY `email` (`email`),
  UNIQUE KEY `user_id` (`user_id`),
  CONSTRAINT `teachingassistant_ibfk_1` FOREIGN KEY (`user_id`) REFERENCES `useraccount` (`user_id`) ON DELETE CASCADE
) ENGINE=InnoDB AUTO_INCREMENT=7 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `teachingassistant`
--

LOCK TABLES `teachingassistant` WRITE;
/*!40000 ALTER TABLE `teachingassistant` DISABLE KEYS */;
INSERT INTO `teachingassistant` VALUES (1,'Ashwini Chitturi','ashwini24021@iiitd.ac.in','CSE','M.Tech',4,1),(2,'Sharen Ganesh','sharen25003@iiitd.ac.in','CSE','M.Tech',5,1),(3,'Shivangi Gaur','shivangi24085@iiitd.ac.in','CSE','M.Tech',6,1),(4,'FGH','FGH@iiitd.ac.in','CSE','MTECH',30,1),(5,'Abhay','tanish24578@iiitd.ac.in','EVE','MTech',40,1),(6,'rahul ','rahul24678@iiitd.ac.in','cse','mtech',56,1);
/*!40000 ALTER TABLE `teachingassistant` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `useraccount`
--

DROP TABLE IF EXISTS `useraccount`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `useraccount` (
  `user_id` int NOT NULL AUTO_INCREMENT,
  `username` varchar(50) NOT NULL,
  `password_hash` varchar(255) NOT NULL,
  `role` varchar(20) NOT NULL,
  PRIMARY KEY (`user_id`),
  UNIQUE KEY `username` (`username`),
  CONSTRAINT `useraccount_chk_1` CHECK ((`role` in (_utf8mb4'Student',_utf8mb4'Instructor',_utf8mb4'TA',_utf8mb4'Admin')))
) ENGINE=InnoDB AUTO_INCREMENT=63 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `useraccount`
--

LOCK TABLES `useraccount` WRITE;
/*!40000 ALTER TABLE `useraccount` DISABLE KEYS */;
INSERT INTO `useraccount` VALUES (1,'prof_mukesh','$2b$12$Ivuy0hHHnvT6BmAub1RBteb0MVKQVWSiMIg7zV.XO2ioIU4cPmOuO','Instructor'),(2,'prof_vikram','$2b$12$tnYIpwozpKXqcC2ClNFlouWBlEMWRWMiijO1oEvjapmrAMUxT4XBC','Instructor'),(3,'admin_user','$2b$12$xHac6aZ9fB4elgGsbAqVZe.dHv1hqYQxAkm7NpywVu1blNVwaOE9K','Admin'),(4,'ashwini_ta','$2b$12$xrgm0KEwZ9SDm7J3826DhOOkbCjih07Jeafh5D3eHiQUhgtU/NX5i','TA'),(5,'sharen_ta','$2b$12$BSGFfhqGuUL1fm1RW7oNNO8QFfThXUVxMBvbLe1q.IwCOF3UybyWy','TA'),(6,'shivangi_ta','$2b$12$GXSD0KE.O3kUUdTcURhJl.x98XGTlZyuzyGPhaM0YL0H5k7R7wcOW','TA'),(7,'daksh_student','$2b$12$e4sdWWSkilsbJr5hHuzzSOPWKxsbF9HiyAl.cU7ySIH47IqUmF3Ta','Student'),(8,'tanish_student','$2b$12$thGQdcVHFdWtPxlapsC5Z.mMdABrSQvS0LLdIZvPnsNS25ByccE5i','Student'),(9,'shivanshu_student','$2b$12$4fycG1khFu.arowAiyj9MeTdXpYDIBbIr/UOSsAMT9MWxsx5EOiP2','Student'),(10,'chitraksh_student','$2b$12$PoWXAp0VKUcBAMLSR4M30eQF4nLf6WE2QXwpt0yM/SDj.U/BCGD1S','Student'),(11,'emad_student','$2b$12$OTdtX7MPiNNf667mQUM0LuNpzYW5Tn9uvQNfFzdvxWdKhT9N9b94m','Student'),(12,'jazl_student','$2b$12$T9TuFDrDFCzisAhCMG1Z9.YyBtn5LBvFqpafQPBQLThzpg5Ie.Ms6','Student'),(13,'divyaraj_student','$2b$12$kwC5fyj/KOIx2V2nifQqH.pQl7vBtGCXr36X1THeKDetNN0upBEQK','Student'),(14,'prof_sambuddho','$2b$12$B7H0.yDgeB/enqeeYnv9YetTTXiJd5QqCzzNVZ5T0s1qHq9sZ/mwy','Instructor'),(15,'naveen_student','$2b$12$pgel4c0BVy/EIk8bJ8a5cOR/0LFx/fMlHiAqA7O7e6bd.enXfJXBq','Student'),(16,'prof_richa','$2b$12$J6ZTIEKs9C.RZWtxHs6vBuNCZFX5LvXUmtwkWWxvqjV3lnoEL4FNq','Instructor'),(26,'abc','$2b$12$TV/c6kI3zfaeL8KBKnWq6eBP/qMGUMnGt4WkYl.YLZpevaXy0qEYK','Student'),(27,'Prof_Gautam','$2b$12$lJj.DcHDzYK9xLEIc1KAXes3JQn/5acxxKb/wDyBKpSLKtn20v2ta','Instructor'),(28,'uvw','$2b$12$FHXCqBqHJL9c1gs5g68OpuB4kMFBzO.dGO3oFVMsKht/BJiuKkIDi','Student'),(29,'Prof_Ojaswa','$2b$12$crL/G5IIuHcYZSfndx9WO.xZlKC94iQeouT4FK8bYCaUgaYSvsoPe','Instructor'),(30,'FGH','$2b$12$qVqCbm429YtR01ypI4mcv.3g9yi3CsC1X0eIF6fGZVP5SAGZ8IuQO','TA'),(40,'Abhay','$2b$12$7E6pJU74nQfI0S4UR85WJ.5wUqMFz/lNN6Jl647iujKOSDoIT13sq','TA'),(52,'Akshat ','$2b$12$cxW/MBeofxFuw54TR/CyxO/Foul/SGXG5QhUZDQ4y.RyjiV0rMzbO','Student'),(55,'Yash ','$2b$12$1svH26XEJ4jSiO0e15/Qv.EqZHIaV/9f276KGKA58YrcQUTuk/C7O','Student'),(56,'rahul ','$2b$12$9rNRrxDWBRcQX5QYIbR3A.ufpXWe92cw1/BSlE4IJ2.sxghCa.jdS','TA'),(59,'Akash ','$2b$12$h7A.W6l2/RlrMXh9Xfbj6.YSNDGdCp.mqNqRv1C7mOUGY6xQ12mf2','Student'),(62,'Aniket ','$2b$12$wDwCDy2f5.2mt./xs1nXwer4srsYHCJKg2wSqbXLCE5p5WzBoJWTy','Student');
/*!40000 ALTER TABLE `useraccount` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Dumping routines for database 'project_db'
--

--
-- Final view structure for view `activetas`
--

/*!50001 DROP VIEW IF EXISTS `activetas`*/;
/*!50001 SET @saved_cs_client          = @@character_set_client */;
/*!50001 SET @saved_cs_results         = @@character_set_results */;
/*!50001 SET @saved_col_connection     = @@collation_connection */;
/*!50001 SET character_set_client      = utf8mb4 */;
/*!50001 SET character_set_results     = utf8mb4 */;
/*!50001 SET collation_connection      = utf8mb4_0900_ai_ci */;
/*!50001 CREATE ALGORITHM=UNDEFINED */
/*!50013 DEFINER=`root`@`localhost` SQL SECURITY DEFINER */
/*!50001 VIEW `activetas` AS select `teachingassistant`.`name` AS `name`,`teachingassistant`.`email` AS `email` from `teachingassistant` where (`teachingassistant`.`is_active` = true) */;
/*!50001 SET character_set_client      = @saved_cs_client */;
/*!50001 SET character_set_results     = @saved_cs_results */;
/*!50001 SET collation_connection      = @saved_col_connection */;
/*!40103 SET TIME_ZONE=@OLD_TIME_ZONE */;

/*!40101 SET SQL_MODE=@OLD_SQL_MODE */;
/*!40014 SET FOREIGN_KEY_CHECKS=@OLD_FOREIGN_KEY_CHECKS */;
/*!40014 SET UNIQUE_CHECKS=@OLD_UNIQUE_CHECKS */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40101 SET CHARACTER_SET_RESULTS=@OLD_CHARACTER_SET_RESULTS */;
/*!40101 SET COLLATION_CONNECTION=@OLD_COLLATION_CONNECTION */;
/*!40111 SET SQL_NOTES=@OLD_SQL_NOTES */;

-- Dump completed on 2026-04-29  1:32:50
